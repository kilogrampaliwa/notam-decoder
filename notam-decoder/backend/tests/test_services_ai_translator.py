"""
Tests for app/services/ai_translator.py (legacy LLM translator service).
Covers translate_notam, _call_with_retry, _call_openrouter, _strip_fences,
_parse_and_validate using mocked aiohttp.
"""
import json
from unittest.mock import AsyncMock, MagicMock, patch
import os

import pytest
import aiohttp

from app.services.ai_translator import (
    _call_with_retry,
    _parse_and_validate,
    _strip_fences,
    translate_notam,
)


# ---------------------------------------------------------------------------
# _strip_fences unit tests
# ---------------------------------------------------------------------------

def test_strip_fences_no_fence():
    assert _strip_fences('{"key": "val"}') == '{"key": "val"}'


def test_strip_fences_with_json_fence():
    raw = '```json\n{"key": "val"}\n```'
    assert _strip_fences(raw) == '{"key": "val"}'


def test_strip_fences_opening_only():
    raw = '```\n{"key": "val"}'
    result = _strip_fences(raw)
    assert "key" in result


def test_strip_fences_whitespace():
    assert _strip_fences("  plain  ") == "plain"


# ---------------------------------------------------------------------------
# _parse_and_validate
# ---------------------------------------------------------------------------

_VALID_RESPONSE = json.dumps({
    "summary": "Runway closed for maintenance.",
    "affected_area": "RWY 29L",
    "valid_from": "2025-02-01T06:00:00Z",
    "valid_to": None,
    "abbreviations": [{"term": "RWY", "meaning": "Runway"}],
    "severity": "high",
    "recommendation": "Use alternate runway.",
})


def test_parse_and_validate_valid():
    result = _parse_and_validate(_VALID_RESPONSE)
    assert result["severity"] == "high"
    assert result["summary"] == "Runway closed for maintenance."
    assert len(result["abbreviations"]) == 1


def test_parse_and_validate_non_json_raises_value_error():
    with pytest.raises(ValueError, match="non-JSON"):
        _parse_and_validate("not json {{")


def test_parse_and_validate_missing_required_field():
    bad = json.dumps({"summary": "test", "affected_area": "X"})
    with pytest.raises(ValueError, match="Missing fields"):
        _parse_and_validate(bad)


def test_parse_and_validate_invalid_severity_reset():
    resp = json.dumps({
        "summary": "X", "affected_area": "Y",
        "severity": "critical",   # invalid
        "recommendation": "Z",
    })
    result = _parse_and_validate(resp)
    assert result["severity"] == "low"


def test_parse_and_validate_adds_defaults():
    resp = json.dumps({
        "summary": "X", "affected_area": "Y",
        "severity": "low", "recommendation": "Z",
    })
    result = _parse_and_validate(resp)
    assert result.get("valid_from") is None
    assert result.get("valid_to") is None


def test_parse_and_validate_strips_invalid_abbreviations():
    resp = json.dumps({
        "summary": "X", "affected_area": "Y",
        "severity": "low", "recommendation": "Z",
        "abbreviations": [{"bad": "no term key"}, {"term": "RWY", "meaning": "Runway"}],
    })
    result = _parse_and_validate(resp)
    # Only the valid abbreviation survives
    assert len(result["abbreviations"]) == 1


def test_parse_and_validate_fenced_json():
    fenced = f"```json\n{_VALID_RESPONSE}\n```"
    result = _parse_and_validate(fenced)
    assert result["severity"] == "high"


# ---------------------------------------------------------------------------
# translate_notam – no API key
# ---------------------------------------------------------------------------

async def test_translate_notam_no_api_key_raises():
    """When OPENROUTER_API_KEY is absent, raise RuntimeError."""
    old = os.environ.pop("OPENROUTER_API_KEY", None)
    try:
        with pytest.raises(RuntimeError, match="not set"):
            await translate_notam("RWY 29L CLSD", "en")
    finally:
        if old is not None:
            os.environ["OPENROUTER_API_KEY"] = old


# ---------------------------------------------------------------------------
# _call_with_retry
# ---------------------------------------------------------------------------

async def test_call_with_retry_success_first_attempt():
    async def mock_caller(payload, headers):
        return _VALID_RESPONSE

    with patch("app.services.ai_translator._call_openrouter", new=mock_caller):
        result = await _call_with_retry({}, {})

    assert result["severity"] == "high"


async def test_call_with_retry_parse_error_retries():
    call_count = 0

    async def mock_caller(payload, headers):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return "not json"
        return _VALID_RESPONSE

    with patch("app.services.ai_translator._call_openrouter", new=mock_caller):
        result = await _call_with_retry({}, {})

    assert call_count == 2
    assert result["severity"] == "high"


async def test_call_with_retry_all_fail_raises_runtime():
    async def always_bad(payload, headers):
        return "not json"

    with patch("app.services.ai_translator._call_openrouter", new=always_bad):
        with pytest.raises(RuntimeError, match="Translation failed"):
            await _call_with_retry({}, {})


async def test_call_with_retry_http_error_no_retry():
    call_count = 0

    async def http_error(payload, headers):
        nonlocal call_count
        call_count += 1
        raise aiohttp.ClientError("network error")

    with patch("app.services.ai_translator._call_openrouter", new=http_error):
        with pytest.raises(RuntimeError):
            await _call_with_retry({}, {})

    # http errors do retry (2 attempts)
    assert call_count == 2


async def test_call_with_retry_429_breaks_immediately():
    call_count = 0

    async def rate_limited(payload, headers):
        nonlocal call_count
        call_count += 1
        raise aiohttp.ClientError("429 Too Many Requests")

    with patch("app.services.ai_translator._call_openrouter", new=rate_limited):
        with pytest.raises(RuntimeError):
            await _call_with_retry({}, {})

    # breaks out of retry loop on 429
    assert call_count == 1


# ---------------------------------------------------------------------------
# translate_notam – mocked aiohttp (covers _call_openrouter body)
# ---------------------------------------------------------------------------

async def test_translate_notam_with_mocked_api(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-xxx")

    mock_resp_data = {
        "choices": [{"message": {"content": _VALID_RESPONSE}}]
    }

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json = AsyncMock(return_value=mock_resp_data)
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)

    mock_post = MagicMock()
    mock_post.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_post.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.post = MagicMock(return_value=mock_post)
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    with patch("aiohttp.ClientSession", return_value=mock_session):
        result = await translate_notam("RWY 29L CLSD FOR MAINTENANCE", "en")

    assert result["severity"] == "high"
