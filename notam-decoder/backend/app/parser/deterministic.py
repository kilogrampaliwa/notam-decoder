from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_LIB_DIR = Path(__file__).parent.parent.parent / "library"


def _load_json(filename: str) -> dict:
    try:
        return json.loads((_LIB_DIR / filename).read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Failed to load %s: %s", filename, exc)
        return {}


_QCODES: dict[str, dict] = _load_json("qcodes.json")
_ABBREVIATIONS: dict[str, str] = _load_json("abbreviations.json")
# Sorted longest-first so multi-word entries (e.g. "CAT III") win over shorter ones ("CAT")
_ABBREV_SORTED: list[tuple[str, str]] = sorted(
    _ABBREVIATIONS.items(), key=lambda x: len(x[0]), reverse=True
)

# Splits on labeled NOTAM fields — requires the label be at start-of-string,
# after a newline, or after any horizontal whitespace character.
_RE_SECTION = re.compile(r'(?:(?:^|(?<=\n)|(?<=[^\S\n])))([A-GQ])\)\s*', re.MULTILINE)

# Coord+radius packed into the last Q-line field, e.g. "5210N02100E005"
_RE_COORD_RADIUS = re.compile(r'^(\d{4}[NS]\d{5}[EW])(\d{3})$')

_DATE_FMT = "%y%m%d%H%M"

_SEVERITY_BUMP_WORDS = frozenset({"CLSD", "CLOSED", "UNSERVICEABLE", "U/S"})
_HIGH_SEVERITY_PHRASES = frozenset({"CAT II", "CAT III"})
_HIGH_SEVERITY_NEG_CONTEXT = frozenset({"NOT", "UNSERVICEABLE", "CLSD", "CLOSED"})


def _split_sections(text: str) -> dict[str, str]:
    """Split NOTAM text into a dict of labeled sections, e.g. {'Q': '...', 'E': '...'}.

    Uses `re.split` with a capturing group so the label letters are returned
    interleaved with their content.
    """
    parts = _RE_SECTION.split(text)
    sections: dict[str, str] = {}
    # parts layout: [text_before_first_label, label1, content1, label2, content2, ...]
    i = 1
    while i + 1 < len(parts):
        label = parts[i].upper()
        content = parts[i + 1].strip()
        if content:
            sections[label] = content
        i += 2
    return sections


def _parse_date(s: str) -> str | None:
    """Parse YYMMDDHHMM UTC string to ISO 8601. Returns None on any parse error."""
    try:
        dt = datetime.strptime(s.strip()[:10], _DATE_FMT).replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except ValueError:
        return None


def _parse_qline(content: str) -> dict[str, str] | None:
    """Parse Q-line content (everything after 'Q)') into its 9 named fields.

    Returns None if the content cannot be parsed as a valid Q-line.
    """
    # Strip all whitespace — Q-line sometimes has spaces inside coordinate field
    content = re.sub(r'\s+', '', content)
    parts = content.split('/')
    if len(parts) < 8:
        return None

    fir    = parts[0]
    qcode  = parts[1]
    traffic = parts[2]
    purpose = parts[3]
    scope  = parts[4]
    lower  = parts[5]
    upper  = parts[6]

    if not (qcode and qcode[0] == 'Q' and len(qcode) == 5):
        return None

    if len(parts) >= 9:
        coords = parts[7]
        radius = parts[8]
    else:
        last = parts[7]
        m = _RE_COORD_RADIUS.match(last)
        coords, radius = (m.group(1), m.group(2)) if m else (last, "")

    return {
        "fir":      fir,
        "qcode":    qcode,
        "traffic":  traffic,
        "purpose":  purpose,
        "scope":    scope,
        "lower_alt": lower,
        "upper_alt": upper,
        "coords":   coords,
        "radius":   radius,
    }


def _compute_severity(qcode_info: dict, e_text: str) -> str:
    """Determine final severity from Q-code default + E-field keyword cross-check."""
    severity = qcode_info.get("severity", "low")
    e_upper = e_text.upper()

    # High-severity phrases override everything
    if any(phrase in e_upper for phrase in _HIGH_SEVERITY_PHRASES):
        return "high"

    # IFR combined with a negative context word → high
    if "IFR" in e_upper and any(kw in e_upper for kw in _HIGH_SEVERITY_NEG_CONTEXT):
        return "high"

    # Closure/unserviceability keywords bump low → medium
    if severity == "low" and any(kw in e_upper for kw in _SEVERITY_BUMP_WORDS):
        return "medium"

    return severity


def _lookup_abbreviations(text: str) -> list[dict[str, str]]:
    """Return a deduplicated list of known abbreviations found in text.

    Longer dictionary entries are checked first so e.g. "CAT III" is matched
    before "CAT" when both appear in the text.
    """
    text_upper = text.upper()
    seen: set[str] = set()
    result: list[dict[str, str]] = []

    for abbrev, meaning in _ABBREV_SORTED:
        if abbrev in seen:
            continue
        # Non-alphanumeric boundaries so we don't match "ILS" inside "MILS"
        pattern = r'(?<![A-Z0-9])' + re.escape(abbrev) + r'(?![A-Z0-9])'
        if re.search(pattern, text_upper):
            result.append({"term": abbrev, "meaning": meaning})
            seen.add(abbrev)

    return result


def parse(notam_text: str) -> dict[str, Any] | None:
    """Attempt a fully deterministic parse of a standard ICAO NOTAM.

    Returns a result dict on success (parse_method='exact') or None if any
    required field is missing — which signals the fuzzy parser to take over.

    Required for success: a valid Q-line with a 5-char Q-code, and a parseable
    B) date. C) is optional (null valid_to for PERM / absent C field).
    """
    sections = _split_sections(notam_text.strip())

    q_raw = sections.get("Q")
    if not q_raw:
        logger.debug("det_parse failed: no Q) section")
        return None

    q_fields = _parse_qline(q_raw)
    if not q_fields:
        logger.debug("det_parse failed: malformed Q) line — %s", q_raw[:80])
        return None

    b_raw = sections.get("B")
    if not b_raw:
        logger.debug("det_parse failed: no B) field")
        return None

    valid_from = _parse_date(b_raw.split()[0] if ' ' in b_raw else b_raw)
    if valid_from is None:
        logger.debug("det_parse failed: bad B) date — %s", b_raw[:20])
        return None

    c_raw = (sections.get("C") or "").split()[0] if sections.get("C") else ""
    valid_to: str | None = None
    if c_raw and c_raw.upper() != "PERM":
        valid_to = _parse_date(c_raw)

    qcode = q_fields["qcode"]
    qcode_info = _QCODES.get(qcode)
    if qcode_info is None:
        logger.info("Unknown Q-code %s — using generic defaults", qcode)
        qcode_info = {"severity": "low", "template_key": "generic", "description": qcode}

    e_text = sections.get("E", "")
    severity = _compute_severity(qcode_info, e_text)

    a_raw = sections.get("A", "")
    icao = a_raw.split()[0] if a_raw else None

    return {
        "summary":       None,           # filled by Jinja template engine
        "affected_area": icao or q_fields["fir"] or None,
        "valid_from":    valid_from,
        "valid_to":      valid_to,
        "abbreviations": _lookup_abbreviations(e_text),
        "severity":      severity,
        "recommendation": None,          # filled by Jinja template engine
        "parse_method":  "exact",
        "template_key":  qcode_info.get("template_key", "generic"),
        "_extracted": {
            **q_fields,
            "icao":        icao,
            "e_text":      e_text,
            "schedule":    sections.get("D"),
            "lower_limit": sections.get("F"),
            "upper_limit": sections.get("G"),
        },
    }
