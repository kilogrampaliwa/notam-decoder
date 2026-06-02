from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any

import aiohttp
from fastapi import HTTPException

from app.messages import Msg
from app.security import sanitize_for_llm

logger = logging.getLogger(__name__)

_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_MAX_INPUT_CHARS = 4_000
_TIMEOUT_S = 15.0
_MAX_TOKENS = 400

# Exact system prompt from spec — sent as role:"system", never role:"user"
_SYSTEM_PROMPT = (
    "You are an aviation data parser. Extract only the fields listed below from the NOTAM fragment.\n"
    "Return ONLY valid JSON — no explanation, no markdown fences.\n\n"
    "Fields to extract (return null if not present — do not guess):\n"
    "{\n"
    '  "summary": "1–2 plain English sentences, no jargon",\n'
    '  "affected_area": "specific runway/navaid/airspace/frequency",\n'
    '  "valid_from": "ISO 8601 datetime or null",\n'
    '  "valid_to": "ISO 8601 datetime or null",\n'
    '  "severity": "low | medium | high",\n'
    '  "recommendation": "one actionable sentence for the crew"\n'
    "}\n\n"
    "Severity rules: high=runway closure or IFR navaid outage, "
    "medium=frequency/lighting change, low=advisory.\n"
    "Return null for any field not clearly stated in the input. Do not invent values."
)

_VALID_SEVERITIES = frozenset({"low", "medium", "high"})

# Hallucination check patterns
_RE_RUNWAY_DESIG = re.compile(r"\b\d{2}[LRC]\b")   # e.g. 27L, 09R
_RE_FREQ = re.compile(r"\b1[12]\d\.\d{3}\b")         # VHF/UHF aviation comms

# Common words that are NOT navaid names — excluded from identifier check
_COMMON_WORDS = frozenset({
    "THE", "AND", "FOR", "ARE", "DUE", "NOT", "USE", "ALL", "MAY", "CAN",
    "HAS", "ITS", "NEW", "OUT", "OFF", "OPS", "RWY", "ILS", "VOR", "NDB",
    "GPS", "ATC", "IFR", "VFR", "SID", "APP", "DEP", "ARR", "LDG", "TKOF",
    "ACFT", "INTL", "TWY", "APCH", "CLSD", "AVBL", "AUTH", "FREQ", "ELEV",
    "AMSL", "STAR", "RNAV", "GNSS", "NM", "FT", "FL", "MSL", "AGL", "UTC",
    "LOW", "HIGH", "MID",
})
_RE_IDENT = re.compile(r"\b[A-Z]{2,5}\b")


# ── Internal helpers ──────────────────────────────────────────────────────────

def _prepare_input(notam_text: str, parsed: dict) -> str:
    """Return at most 4000 chars, preferring the E-field for long inputs."""
    if len(notam_text) <= _MAX_INPUT_CHARS:
        return notam_text
    e_text = (parsed.get("_extracted") or {}).get("e_text", "")
    if e_text and len(e_text) <= _MAX_INPUT_CHARS:
        logger.debug("LLM input truncated to E-field (%d chars)", len(e_text))
        return e_text
    logger.debug("LLM input truncated to %d chars", _MAX_INPUT_CHARS)
    return notam_text[:_MAX_INPUT_CHARS]


def _strip_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
    return raw.strip()


def _hallucination_check(data: dict, input_text: str) -> None:
    """Raise ValueError if LLM output references content absent from input."""
    input_upper = input_text.upper()

    for field in ("affected_area", "summary"):
        field_upper = (data.get(field) or "").upper()

        # Runway designators: require suffix (L/R/C) to avoid false-positive on bare numbers
        for m in _RE_RUNWAY_DESIG.finditer(field_upper):
            if m.group(0) not in input_upper:
                raise ValueError(f"runway designator '{m.group(0)}' absent from input")

        # Aviation frequencies
        for m in _RE_FREQ.finditer(field_upper):
            if m.group(0) not in input_upper:
                raise ValueError(f"frequency '{m.group(0)}' absent from input")

    # Navaid/facility identifiers in affected_area only (most specific field)
    affected_upper = (data.get("affected_area") or "").upper()
    for m in _RE_IDENT.finditer(affected_upper):
        token = m.group(0)
        if token not in _COMMON_WORDS and token not in input_upper:
            raise ValueError(f"identifier '{token}' absent from input")


def _validate(data: dict, input_text: str) -> None:
    """Validate and normalise LLM response in-place. Raise ValueError on fatal issues."""
    if data.get("severity") not in _VALID_SEVERITIES:
        data["severity"] = "low"   # safe default; not a hallucination

    _hallucination_check(data, input_text)


async def _call_llm(user_content: str) -> str:
    """POST to OpenRouter and return raw response text. Raises HTTPException on HTTP errors."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail=Msg.SERVICE_UNAVAILABLE)

    model = os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user",   "content": user_content},
        ],
        "temperature": 0.1,
        "max_tokens": _MAX_TOKENS,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://notam-decoder.app",
        "X-Title": "NOTAM Decoder",
    }

    timeout = aiohttp.ClientTimeout(total=_TIMEOUT_S)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(_OPENROUTER_URL, json=payload, headers=headers) as resp:
            if resp.status == 429:
                raise HTTPException(status_code=429, detail=Msg.RATE_LIMIT_AI)
            resp.raise_for_status()
            body = await resp.json()
            return _strip_fences(body["choices"][0]["message"]["content"])


async def _call_with_retry(user_content: str, input_text: str) -> dict:
    """Call LLM with one retry on JSON-parse failure. All other errors raise immediately."""
    for attempt in range(1, 3):  # attempts 1, 2 (2 total = 1 retry)
        try:
            raw = await _call_llm(user_content)
        except HTTPException:
            raise
        except asyncio.TimeoutError:
            logger.error("LLM timeout after %.0fs", _TIMEOUT_S)
            raise HTTPException(status_code=504, detail=Msg.AI_TIMEOUT)
        except aiohttp.ClientResponseError as exc:
            logger.error("LLM HTTP error: %s", exc)
            raise HTTPException(status_code=502, detail=Msg.AI_ERROR)
        except Exception as exc:
            logger.error("LLM unexpected error: %s", exc)
            raise HTTPException(status_code=503, detail=Msg.SERVICE_UNAVAILABLE)

        try:
            data = json.loads(raw)
            _validate(data, input_text)
            return data
        except json.JSONDecodeError:
            logger.warning("LLM attempt %d/2: non-JSON response (%.80s…)", attempt, raw)
            # loop continues — one retry on bad JSON
        except ValueError as exc:
            logger.warning("LLM response rejected: %s", exc)
            raise HTTPException(status_code=502, detail=Msg.AI_HALLUCINATION)

    logger.error("LLM fallback: both attempts returned non-JSON")
    raise HTTPException(status_code=502, detail=Msg.AI_ERROR)


# ── Public API ────────────────────────────────────────────────────────────────

async def fill_gaps(
    parsed: dict[str, Any],
    notam_text: str,
    language: str = "en",  # noqa: ARG001 — translation is wired in Step 7
) -> dict[str, Any]:
    """Fill null fields in *parsed* using the LLM.

    Parser-extracted fields always take precedence.
    Returns an updated copy with parse_method="llm".
    """
    input_fragment = _prepare_input(notam_text, parsed)
    user_content = sanitize_for_llm(input_fragment)

    logger.info(
        "LLM fallback triggered: prior_method=%s gaps=%s input_chars=%d",
        parsed.get("parse_method"),
        parsed.get("fuzzy_gaps", []),
        len(input_fragment),
    )

    llm_data = await _call_with_retry(user_content, input_fragment)

    # Merge: parser values always win; LLM fills only what was null
    result = dict(parsed)
    result["parse_method"] = "llm"
    result.pop("fuzzy_gaps", None)  # gaps resolved (or best-effort)

    for field in ("summary", "affected_area", "valid_from", "valid_to", "severity", "recommendation"):
        if not result.get(field):
            result[field] = llm_data.get(field)

    logger.info(
        "LLM fallback complete: summary=%s severity=%s",
        bool(result.get("summary")),
        result.get("severity"),
    )
    return result
