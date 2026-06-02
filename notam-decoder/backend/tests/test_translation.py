"""
Tests for app/translator.py (translation pipeline).

All LLM calls are mocked.  The X-Translation-Failed header behaviour is tested
in test_main.py (requires the full HTTP stack).
"""
import json

import pytest
from unittest.mock import AsyncMock, patch

from app.translator import translate_fields

_BASE = {
    "summary": "Runway 29L is closed.",
    "affected_area": "EPWA",
    "valid_from": "2025-02-01T06:00:00+00:00",
    "valid_to": None,
    "abbreviations": [],
    "severity": "high",
    "recommendation": "Use alternate runway.",
    "parse_method": "exact",
}


def _resp(**overrides) -> str:
    payload = {
        "summary": "Piste 29L fermée.",
        "affected_area": "EPWA",
        "recommendation": "Utiliser piste de rechange.",
        **overrides,
    }
    return json.dumps(payload)


# ---------------------------------------------------------------------------
# English → no LLM call
# ---------------------------------------------------------------------------

async def test_english_skips_llm():
    with patch("app.translator._call_llm", new=AsyncMock()) as mock_llm:
        result, failed = await translate_fields(_BASE, "en")
    mock_llm.assert_not_called()
    assert not failed
    assert result is _BASE


# ---------------------------------------------------------------------------
# Successful translation
# ---------------------------------------------------------------------------

async def test_polish_translates_three_fields():
    resp = json.dumps({
        "summary": "Droga startowa 29L jest zamknięta.",
        "affected_area": "EPWA",
        "recommendation": "Użyj alternatywnej drogi startowej.",
    })
    with patch("app.translator._call_llm", new=AsyncMock(return_value=resp)):
        result, failed = await translate_fields(_BASE, "pl")

    assert not failed
    assert result["summary"] == "Droga startowa 29L jest zamknięta."
    assert result["recommendation"] == "Użyj alternatywnej drogi startowej."
    assert result["valid_from"] == _BASE["valid_from"]  # dates untouched


async def test_icao_code_preserved_in_affected_area():
    resp = json.dumps({
        "summary": "Pista 29L chiusa.",
        "affected_area": "EPWA",
        "recommendation": "Usare pista alternativa.",
    })
    with patch("app.translator._call_llm", new=AsyncMock(return_value=resp)):
        result, failed = await translate_fields(_BASE, "it")

    assert not failed
    assert result["affected_area"] == "EPWA"


async def test_translation_does_not_modify_non_translatable_fields():
    resp = _resp()
    with patch("app.translator._call_llm", new=AsyncMock(return_value=resp)):
        result, failed = await translate_fields(_BASE, "fr")

    assert not failed
    assert result["severity"] == _BASE["severity"]
    assert result["valid_from"] == _BASE["valid_from"]
    assert result["parse_method"] == _BASE["parse_method"]


# ---------------------------------------------------------------------------
# Failure paths
# ---------------------------------------------------------------------------

async def test_network_error_returns_english_failed_true():
    async def boom(*_a, **_kw):
        raise RuntimeError("network down")

    with patch("app.translator._call_llm", new=boom):
        result, failed = await translate_fields(_BASE, "de")

    assert failed
    assert result["summary"] == _BASE["summary"]


async def test_missing_key_in_response_returns_english():
    # Response lacks 'recommendation'
    incomplete = json.dumps({"summary": "translated", "affected_area": "EPWA"})
    with patch("app.translator._call_llm", new=AsyncMock(return_value=incomplete)):
        result, failed = await translate_fields(_BASE, "de")

    assert failed
    assert result["summary"] == _BASE["summary"]  # unchanged English


async def test_retry_on_json_error_second_attempt_succeeds():
    call_count = 0

    async def mock_llm(*_a, **_kw):
        nonlocal call_count
        call_count += 1
        return "not json" if call_count == 1 else _resp()

    with patch("app.translator._call_llm", new=mock_llm):
        result, failed = await translate_fields(_BASE, "fr")

    assert call_count == 2
    assert not failed


async def test_both_attempts_non_json_returns_english():
    with patch("app.translator._call_llm", new=AsyncMock(return_value="not json")):
        result, failed = await translate_fields(_BASE, "cs")

    assert failed
    assert result is _BASE


# ---------------------------------------------------------------------------
# All 14 non-English languages accepted
# ---------------------------------------------------------------------------

async def test_all_non_english_languages_accepted():
    languages = [
        "pl", "de", "fr", "es", "it", "pt",
        "nl", "cs", "sk", "hu", "ro", "uk", "ru", "tr",
    ]
    resp = _resp()
    for lang in languages:
        with patch("app.translator._call_llm", new=AsyncMock(return_value=resp)):
            result, failed = await translate_fields(_BASE, lang)
        assert not failed, f"Language {lang!r} failed unexpectedly"


# ---------------------------------------------------------------------------
# All-null translatable fields → no LLM call
# ---------------------------------------------------------------------------

async def test_no_translatable_fields_skips_llm():
    empty = {**_BASE, "summary": None, "affected_area": None, "recommendation": None}
    with patch("app.translator._call_llm", new=AsyncMock()) as mock_llm:
        result, failed = await translate_fields(empty, "pl")
    mock_llm.assert_not_called()
    assert not failed


# ---------------------------------------------------------------------------
# _strip_fences unit tests (translator module)
# ---------------------------------------------------------------------------

def test_translator_strip_fences_no_fence():
    from app.translator import _strip_fences as sf
    assert sf('{"a":1}') == '{"a":1}'


def test_translator_strip_fences_with_fence():
    from app.translator import _strip_fences as sf
    raw = '```json\n{"a":1}\n```'
    assert sf(raw) == '{"a":1}'


def test_translator_strip_fences_opening_only():
    from app.translator import _strip_fences as sf
    raw = '```\n{"a":1}'
    result = sf(raw)
    assert '"a"' in result


# ---------------------------------------------------------------------------
# _call_llm no-API-key branch (translator module)
# ---------------------------------------------------------------------------

async def test_translator_call_llm_no_api_key_raises():
    import os
    from app.translator import _call_llm
    old = os.environ.pop("OPENROUTER_API_KEY", None)
    try:
        with pytest.raises(RuntimeError, match="not set"):
            await _call_llm({"summary": "test"}, "Polish")
    finally:
        if old is not None:
            os.environ["OPENROUTER_API_KEY"] = old
