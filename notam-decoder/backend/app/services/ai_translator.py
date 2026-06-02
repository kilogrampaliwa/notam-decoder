from __future__ import annotations

import json
import logging
import os

import aiohttp

from app.models import AbbreviationItem

logger = logging.getLogger(__name__)

_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_DEFAULT_MODEL = "meta-llama/llama-3.3-70b-instruct:free"

_SYSTEM_PROMPT = """You are an expert aviation information officer. Decode the NOTAM (Notice to Airmen) provided by the user into plain language for pilots and dispatchers.

Return ONLY a valid JSON object — no markdown fences, no explanation, no extra text. Match this exact schema:
{{
  "summary": "<1-2 sentences in plain language, no jargon>",
  "affected_area": "<what is affected: runway designator, airspace class/altitude, navaid name, frequency, etc.>",
  "valid_from": "<ISO 8601 datetime string, e.g. 2024-01-15T06:00:00Z, or null>",
  "valid_to": "<ISO 8601 datetime string or null if permanent or unknown>",
  "abbreviations": [{{"term": "<abbreviation>", "meaning": "<full meaning>"}}],
  "severity": "<low|medium|high>",
  "recommendation": "<one actionable sentence for the crew>"
}}

Severity classification:
- high: runway or taxiway closure, airspace closure, ILS/navaid outage affecting instrument approaches
- medium: frequency change, lighting outage, partial airspace restriction, navigation limitation
- low: bird activity, administrative notice, obstacles within safe limits, FYI-only notices

Respond in {language}."""


async def translate_notam(notam: str, language: str) -> dict:
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not set")

    model = os.environ.get("OPENROUTER_MODEL", _DEFAULT_MODEL)
    system_prompt = _SYSTEM_PROMPT.format(language="Polish" if language == "pl" else "English")

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": notam},
        ],
        "temperature": 0.1,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://notam-decoder.app",
        "X-Title": "NOTAM Decoder",
    }

    return await _call_with_retry(payload, headers)


async def _call_with_retry(payload: dict, headers: dict, attempts: int = 2) -> dict:
    last_error: Exception | None = None

    for attempt in range(1, attempts + 1):
        try:
            result = await _call_openrouter(payload, headers)
            return _parse_and_validate(result)
        except (ValueError, KeyError) as exc:
            logger.warning("Attempt %d: parse error — %s", attempt, exc)
            last_error = exc
        except aiohttp.ClientError as exc:
            logger.error("Attempt %d: HTTP error — %s", attempt, exc)
            last_error = exc
            # don't retry on rate limit — propagate immediately so caller can return 429
            if "429" in str(exc):
                break

    raise RuntimeError(f"Translation failed after {attempts} attempts: {last_error}") from last_error


async def _call_openrouter(payload: dict, headers: dict) -> str:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            _OPENROUTER_URL,
            json=payload,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=90),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data["choices"][0]["message"]["content"]


def _strip_fences(raw: str) -> str:
    """Strip markdown code fences that some models wrap around JSON."""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]  # drop opening fence line
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
    return raw.strip()


def _parse_and_validate(raw: str) -> dict:
    raw = _strip_fences(raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Model returned non-JSON: {raw[:200]}") from exc

    required = {"summary", "affected_area", "severity", "recommendation"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"Missing fields in model response: {missing}")

    if data.get("severity") not in ("low", "medium", "high"):
        data["severity"] = "low"

    abbreviations = data.get("abbreviations", [])
    data["abbreviations"] = [
        AbbreviationItem(term=a["term"], meaning=a["meaning"]).model_dump()
        for a in abbreviations
        if isinstance(a, dict) and "term" in a and "meaning" in a
    ]

    data.setdefault("valid_from", None)
    data.setdefault("valid_to", None)

    return data
