from __future__ import annotations

import json
import logging
import os
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_TIMEOUT_S = 15.0
_MAX_TOKENS = 300

LANGUAGE_NAMES: dict[str, str] = {
    "pl": "Polish",    "de": "German",    "fr": "French",
    "es": "Spanish",   "it": "Italian",   "pt": "Portuguese",
    "nl": "Dutch",     "cs": "Czech",     "sk": "Slovak",
    "hu": "Hungarian", "ro": "Romanian",
    "uk": "Ukrainian", "ru": "Russian",   "tr": "Turkish",
}

# Fields to translate — dates, abbreviation terms, and numeric data are excluded
_TRANSLATE_KEYS = ("summary", "affected_area", "recommendation")

_SYSTEM_PROMPT_TMPL = (
    "Translate the following aviation information fields to {language_name}.\n"
    "Preserve exactly: runway designators (e.g. RWY 29L), ICAO codes (e.g. EPWA), "
    "frequencies (e.g. 120.925 MHz), FL values, and all numeric data.\n"
    "Return ONLY valid JSON with the same three keys — no explanation."
)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _strip_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
    return raw.strip()


async def _call_llm(to_translate: dict[str, str], language_name: str) -> str:
    """POST to OpenRouter. Returns raw content string. Raises on all errors."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not set")

    model = os.environ.get("OPENROUTER_TRANSLATION_MODEL", "google/gemini-2.0-flash-exp:free")
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": _SYSTEM_PROMPT_TMPL.format(language_name=language_name),
            },
            {
                "role": "user",
                "content": json.dumps(to_translate, ensure_ascii=False),
            },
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
            resp.raise_for_status()
            body = await resp.json()
            return _strip_fences(body["choices"][0]["message"]["content"])


# ── Public API ────────────────────────────────────────────────────────────────

async def translate_fields(
    parsed: dict[str, Any],
    language: str,
) -> tuple[dict[str, Any], bool]:
    """Translate summary / affected_area / recommendation into *language*.

    Returns ``(updated_parsed, translation_failed)``.
    On any failure: returns the English original unchanged and
    ``translation_failed=True``.  Never raises.
    """
    if language == "en":
        return parsed, False

    language_name = LANGUAGE_NAMES.get(language, language)

    # Only send non-null fields — nothing to do if all three are empty
    to_translate = {k: parsed[k] for k in _TRANSLATE_KEYS if parsed.get(k) is not None}
    if not to_translate:
        return parsed, False

    for attempt in range(1, 4):   # max 3 attempts; retry on 429 and JSON-parse failure
        try:
            raw = await _call_llm(to_translate, language_name)
        except Exception as exc:
            is_rate_limit = "429" in str(exc)
            logger.warning(
                "Translation network error (lang=%s attempt=%d): %s", language, attempt, exc
            )
            if is_rate_limit and attempt < 3:
                import asyncio as _asyncio
                await _asyncio.sleep(2 ** attempt)  # 2s, 4s backoff
                continue
            return parsed, True

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning(
                "Translation attempt %d/2: non-JSON response (lang=%s %.60s…)",
                attempt, language, raw,
            )
            continue   # retry

        # Validate that all keys sent are present in the response
        missing = [k for k in to_translate if k not in data]
        if missing:
            logger.warning(
                "Translation response missing keys %s (lang=%s)", missing, language
            )
            return parsed, True

        result = dict(parsed)
        for key in _TRANSLATE_KEYS:
            if key in data and data[key] is not None:
                result[key] = str(data[key])
        return result, False

    # Both attempts returned non-JSON
    logger.warning("Translation failed after 2 attempts (lang=%s)", language)
    return parsed, True
