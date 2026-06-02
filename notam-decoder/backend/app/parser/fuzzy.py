from __future__ import annotations

import logging
import re
from typing import Any

from app.parser.deterministic import (
    _QCODES,
    _compute_severity,
    _lookup_abbreviations,
    _parse_date,
)

logger = logging.getLogger(__name__)

# ── Pattern recognition regexes ───────────────────────────────────────────────

_RE_QCODE      = re.compile(r'\bQ[A-Z]{4}\b')
_RE_ICAO       = re.compile(r'\b([A-Z]{4})\b')
_RE_DATE       = re.compile(r'\b(\d{10})\b')
_RE_COORD      = re.compile(r'\d{4}[NS]\d{5}[EW]')
_RE_FL         = re.compile(r'FL(\d{2,3})')
_RE_FT         = re.compile(r'(\d{3,5})FT')
_RE_RUNWAY     = re.compile(r'RWY\s?\d{2}[LRC]?(?:/\d{2}[LRC]?)?', re.IGNORECASE)
_RE_FREQ       = re.compile(r'1\d{2}\.\d{3}')
_RE_NOTAM_TYPE = re.compile(r'NOTAM[NRC]')
_RE_PERM       = re.compile(r'\bPERM\b')
# E field marker — tolerates any delimiter in place of the closing paren
_RE_E_MARKER   = re.compile(r'(?:^|[\s/\\|;{},])E[)}\]]\s*', re.MULTILINE)
# F / G section markers — used as stop boundaries for E text extraction
_RE_FG_MARKER  = re.compile(r'(?:^|[\s/\\|;{},])[FG][)}\]]\s*', re.MULTILINE)
# Leading noise at the start of a candidate e-text block
_RE_LEADING_NOISE = re.compile(r'^[/\\|{};,\s]+')

# 4-letter uppercase words that are NOT ICAO airport/FIR codes
_NOT_ICAO = frozenset({
    "NOTAM", "PERM", "TRUE", "AMSL", "GNSS", "RNAV", "CLSD", "ACFT",
    "FROM", "WITH", "ALSO", "INFO", "AREA", "FREQ", "APCH", "TAXI",
    "LAND", "TKOF", "DESC", "ELEV", "ATTN", "BOTH", "ONLY", "TILL",
    "EACH", "OVER", "NEXT", "USED", "WHEN", "WILL", "AVBL", "AUTH",
    "INTL", "SECY", "SECT", "SAFE",
})

# All fields the schema tracks — used to populate fuzzy_gaps
_ALL_FIELDS = ("qcode", "icao", "valid_from", "e_text")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _icao_candidates(text_upper: str) -> list[re.Match]:
    """Return all 4-letter uppercase word matches that look like ICAO codes."""
    return [
        m for m in _RE_ICAO.finditer(text_upper)
        if m.group(1) not in _NOT_ICAO and not m.group(1).startswith("Q")
    ]


def _extract_e_text(text: str, text_upper: str, date_matches: list[re.Match]) -> str | None:
    """Best-effort extraction of the free-text E-field from a malformed NOTAM.

    Strategy (in order):
    1. Explicit E) marker (with loose delimiters)
    2. Text after the last 10-digit date
    3. Text after the Q-code (with structured tokens stripped)
    """
    # Strategy 1: explicit E-marker
    e_m = _RE_E_MARKER.search(text)
    if e_m:
        candidate = text[e_m.end():].strip()
        fg_stop = _RE_FG_MARKER.search(candidate)
        if fg_stop:
            candidate = candidate[: fg_stop.start()].strip()
        candidate = _RE_LEADING_NOISE.sub("", candidate).strip()
        if len(candidate) > 5:
            return candidate

    # Strategy 2: text after last date
    if date_matches:
        last_end = date_matches[-1].end()
        candidate = text[last_end:].strip()
        candidate = _RE_LEADING_NOISE.sub("", candidate).strip()
        # Strip anything that looks like F) / G) markers
        fg_stop = _RE_FG_MARKER.search(candidate)
        if fg_stop:
            candidate = candidate[: fg_stop.start()].strip()
        if len(candidate) > 5:
            return candidate

    # Strategy 3: text after Q-code, stripped of structured tokens
    qcode_m = _RE_QCODE.search(text_upper)
    if qcode_m:
        candidate = text[qcode_m.end():]
        # Remove 10-digit date-like numbers, coordinates, FL-altitudes
        candidate = re.sub(r'\b\d{10}\b', " ", candidate)
        candidate = re.sub(r'\d{4}[NS]\d{5}[EW]\d*', " ", candidate)
        candidate = re.sub(r'\bFL\d{2,3}\b', " ", candidate)
        candidate = re.sub(r'\b[A-Z]{4}\b', " ", candidate)   # strip ICAO tokens
        candidate = re.sub(r'[/\\|{};]+', " ", candidate)
        candidate = re.sub(r'\s{2,}', " ", candidate).strip()
        if len(candidate) > 5:
            return candidate

    return None


# ── Public API ────────────────────────────────────────────────────────────────

def parse(notam_text: str) -> dict[str, Any]:
    """Fuzzy NOTAM parse — called when the deterministic parser fails.

    Scans the raw input for recognisable patterns regardless of delimiter or
    field position.  Returns a result dict with parse_method='fuzzy' when the
    confidence score ≥ 60, or parse_method='llm' when confidence is too low
    (signals the LLM fallback to fill all gaps).

    Unlike the deterministic parser this function never returns None — the
    pipeline always gets something back to work with.
    """
    text = notam_text.strip()
    text_upper = text.upper()
    gaps: list[str] = []

    # ── 1. Q-code ─────────────────────────────────────────────────────────────
    qcode_m = _RE_QCODE.search(text_upper)
    qcode = qcode_m.group(0) if qcode_m else None
    if not qcode:
        gaps.append("qcode")
    qcode_info = _QCODES.get(qcode) if qcode else None
    if qcode_info is None:
        if qcode:
            logger.info("Fuzzy: unknown Q-code %s — generic defaults", qcode)
        qcode_info = {"severity": "low", "template_key": "generic", "description": qcode or ""}

    # ── 2. ICAO / FIR codes ───────────────────────────────────────────────────
    icao_matches = _icao_candidates(text_upper)
    fir: str | None = None
    icao: str | None = None

    if qcode_m and icao_matches:
        q_pos = qcode_m.start()
        before_q = [m for m in icao_matches if m.end() <= q_pos]
        after_q  = [m for m in icao_matches if m.start() > q_pos]
        if before_q:
            fir = before_q[-1].group(1)   # closest ICAO before Q-code = FIR
        if after_q:
            icao = after_q[0].group(1)    # first ICAO after Q-code = aerodrome
        elif icao_matches:
            icao = icao_matches[0].group(1)
    elif icao_matches:
        icao = icao_matches[0].group(1)

    if not icao:
        gaps.append("icao")

    # ── 3. Dates ──────────────────────────────────────────────────────────────
    date_matches = list(_RE_DATE.finditer(text_upper))
    valid_from = _parse_date(date_matches[0].group(1)) if date_matches else None
    valid_to: str | None = None
    if len(date_matches) >= 2:
        valid_to = _parse_date(date_matches[1].group(1))
    elif _RE_PERM.search(text_upper):
        valid_to = None   # PERM → null is correct
    if not valid_from:
        gaps.append("valid_from")

    # ── 4. E-field free text ──────────────────────────────────────────────────
    e_text = _extract_e_text(text, text_upper, date_matches)
    if not e_text:
        gaps.append("e_text")

    # ── 5. Supplementary fields ───────────────────────────────────────────────
    coord_m = _RE_COORD.search(text_upper)
    coords = coord_m.group(0) if coord_m else None

    fl_all = _RE_FL.findall(text_upper)
    lower_alt = fl_all[0] if fl_all else "000"
    upper_alt = fl_all[1] if len(fl_all) >= 2 else "999"

    # ── 6. Severity & abbreviations ───────────────────────────────────────────
    e_for_analysis = e_text or text
    severity = _compute_severity(qcode_info, e_for_analysis)
    abbreviations = _lookup_abbreviations(e_for_analysis)

    # ── 7. Confidence score ───────────────────────────────────────────────────
    score = 0
    if qcode:      score += 40
    if icao:       score += 20
    if valid_from: score += 20
    if e_text:     score += 20

    # score < 60 → LLM must do the heavy lifting (full generation)
    # score ≥ 60 → fuzzy result is usable; LLM fills only the gaps
    parse_method = "fuzzy" if score >= 60 else "llm"
    if parse_method == "llm":
        logger.debug("fuzzy_parse score=%d < 60 — marking for full LLM pass", score)
        # Add remaining schema fields to gaps so LLM knows what to fill
        for f in _ALL_FIELDS:
            if f not in gaps:
                gaps.append(f)
        gaps.append("summary")
        gaps.append("affected_area")
        gaps.append("recommendation")
    else:
        logger.debug("fuzzy_parse score=%d ≥ 60 — returning fuzzy result", score)

    return {
        "summary":        None,
        "affected_area":  icao or fir or None,
        "valid_from":     valid_from,
        "valid_to":       valid_to,
        "abbreviations":  abbreviations,
        "severity":       severity,
        "recommendation": None,
        "parse_method":   parse_method,
        "template_key":   qcode_info.get("template_key", "generic"),
        "fuzzy_gaps":     gaps,
        "_extracted": {
            "fir":         fir,
            "qcode":       qcode,
            "traffic":     None,
            "purpose":     None,
            "scope":       None,
            "lower_alt":   lower_alt,
            "upper_alt":   upper_alt,
            "coords":      coords,
            "radius":      None,
            "icao":        icao,
            "e_text":      e_text or "",
            "schedule":    None,
            "lower_limit": None,
            "upper_limit": None,
        },
    }
