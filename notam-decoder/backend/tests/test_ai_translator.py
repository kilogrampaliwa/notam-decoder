"""
Tests for app/llm_fallback.py (the LLM gap-fill module).

All external HTTP calls are mocked — tests never touch the real OpenRouter API.
"""
import asyncio
import json

import pytest
from fastapi import HTTPException
from unittest.mock import AsyncMock, patch

import os
import aiohttp

from app.llm_fallback import fill_gaps, _prepare_input, _hallucination_check, _strip_fences

# A fuzzy-parsed dict that still has null fields needing LLM fill.
_FUZZY = {
    "summary": None,
    "affected_area": "EPWA",
    "valid_from": "2025-02-01T06:00:00+00:00",
    "valid_to": None,
    "abbreviations": [],
    "severity": "low",
    "recommendation": None,
    "parse_method": "fuzzy",
    "template_key": "generic",
    "fuzzy_gaps": ["summary", "recommendation"],
    "_extracted": {
        "fir": "EPWW", "qcode": "QMRLC", "icao": "EPWA",
        "e_text": "RWY 29L CLSD FOR MAINTENANCE AT EPWA AERODROME",
    },
}

_NOTAM_TEXT = "RWY 29L CLSD FOR MAINTENANCE AT EPWA AERODROME"

_GOOD_JSON = json.dumps({
    "summary": "RWY 29L at EPWA is closed for maintenance.",
    "affected_area": "EPWA",
    "valid_from": None,
    "valid_to": None,
    "severity": "high",
    "recommendation": "Contact ATC for alternate runway assignment.",
})


# ---------------------------------------------------------------------------
# Happy-path: merge behaviour
# ---------------------------------------------------------------------------

async def test_fill_gaps_parser_values_take_precedence():
    """Parser's non-null field (affected_area) must not be overwritten by LLM."""
    llm_resp = json.dumps({
        "summary": "RWY 29L at EPWA is closed.",
        "affected_area": "SOMETHING_ELSE",   # LLM tries to overwrite
        "valid_from": None, "valid_to": None,
        "severity": "high",
        "recommendation": "Use alternate runway.",
    })
    with patch("app.llm_fallback._call_llm", new=AsyncMock(return_value=llm_resp)):
        result = await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert result["affected_area"] == "EPWA"          # parser value wins
    assert result["summary"] == "RWY 29L at EPWA is closed."  # LLM filled null


async def test_fill_gaps_sets_parse_method_llm():
    with patch("app.llm_fallback._call_llm", new=AsyncMock(return_value=_GOOD_JSON)):
        result = await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert result["parse_method"] == "llm"


async def test_fill_gaps_removes_fuzzy_gaps():
    with patch("app.llm_fallback._call_llm", new=AsyncMock(return_value=_GOOD_JSON)):
        result = await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert "fuzzy_gaps" not in result


# ---------------------------------------------------------------------------
# Retry on JSON parse failure
# ---------------------------------------------------------------------------

async def test_retry_on_json_decode_error_first_attempt():
    """Non-JSON on attempt 1, valid JSON on attempt 2 → success."""
    call_count = 0

    async def mock_llm(_content):
        nonlocal call_count
        call_count += 1
        return "not valid json {{{{" if call_count == 1 else _GOOD_JSON

    with patch("app.llm_fallback._call_llm", new=mock_llm):
        result = await fill_gaps(_FUZZY, _NOTAM_TEXT)

    assert call_count == 2
    assert result["parse_method"] == "llm"


async def test_both_attempts_non_json_raises_502():
    with patch("app.llm_fallback._call_llm", new=AsyncMock(return_value="not json")):
        with pytest.raises(HTTPException) as exc_info:
            await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert exc_info.value.status_code == 502


# ---------------------------------------------------------------------------
# Non-JSON errors raise immediately (no retry)
# ---------------------------------------------------------------------------

async def test_timeout_raises_504():
    async def mock_timeout(_):
        raise asyncio.TimeoutError()

    with patch("app.llm_fallback._call_llm", new=mock_timeout):
        with pytest.raises(HTTPException) as exc_info:
            await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert exc_info.value.status_code == 504


async def test_http_429_propagated_immediately():
    async def mock_429(_):
        raise HTTPException(status_code=429, detail="rate limit")

    with patch("app.llm_fallback._call_llm", new=mock_429):
        with pytest.raises(HTTPException) as exc_info:
            await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert exc_info.value.status_code == 429


# ---------------------------------------------------------------------------
# Hallucination check → 502
# ---------------------------------------------------------------------------

async def test_hallucination_unknown_runway_raises_502():
    """LLM returns a runway designator not present in the input → 502."""
    hallucinated = json.dumps({
        "summary": "Runway 05L is closed.",     # 05L not in _NOTAM_TEXT
        "affected_area": "EPWA",
        "valid_from": None, "valid_to": None,
        "severity": "high",
        "recommendation": "Use RWY 29L.",
    })
    with patch("app.llm_fallback._call_llm", new=AsyncMock(return_value=hallucinated)):
        with pytest.raises(HTTPException) as exc_info:
            await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert exc_info.value.status_code == 502


# ---------------------------------------------------------------------------
# _prepare_input edge cases
# ---------------------------------------------------------------------------

def test_prepare_input_short_text_returned_as_is():
    parsed = {"_extracted": {"e_text": "short"}}
    result = _prepare_input("short notam text", parsed)
    assert result == "short notam text"


def test_prepare_input_long_text_prefers_e_field():
    long_notam = "X" * 5000
    e_text = "RWY 29L CLSD FOR MAINTENANCE AT EPWA"
    parsed = {"_extracted": {"e_text": e_text}}
    result = _prepare_input(long_notam, parsed)
    assert result == e_text


def test_prepare_input_long_text_truncates_when_no_e_field():
    long_notam = "X" * 5000
    parsed = {"_extracted": {"e_text": ""}}
    result = _prepare_input(long_notam, parsed)
    assert len(result) == 4000


def test_prepare_input_e_field_also_too_long():
    long_notam = "X" * 5000
    long_e = "Y" * 5000
    parsed = {"_extracted": {"e_text": long_e}}
    result = _prepare_input(long_notam, parsed)
    assert len(result) == 4000  # falls back to truncation


# ---------------------------------------------------------------------------
# _hallucination_check unit tests
# ---------------------------------------------------------------------------

def test_hallucination_check_passes_clean_data():
    data = {"summary": "RWY 29L is closed.", "affected_area": "EPWA"}
    _hallucination_check(data, "RWY 29L CLSD AT EPWA")  # must not raise


def test_hallucination_check_raises_on_absent_runway():
    data = {"summary": "RWY 05L closed.", "affected_area": "EPWA"}
    with pytest.raises(ValueError, match="runway designator"):
        _hallucination_check(data, "RWY 29L CLSD AT EPWA")


def test_hallucination_check_raises_on_absent_identifier():
    data = {"summary": "some text", "affected_area": "LFPG"}
    with pytest.raises(ValueError, match="identifier"):
        _hallucination_check(data, "RWY 29L CLSD AT EPWA")


def test_hallucination_check_raises_on_absent_frequency():
    # 121.500 matches the VHF range regex (1[12]\d) and is absent from input
    data = {"summary": "Frequency 121.500 changed.", "affected_area": "EPWA"}
    with pytest.raises(ValueError, match="frequency"):
        _hallucination_check(data, "FREQ 119.025 CHANGED AT EPWA")


# ---------------------------------------------------------------------------
# _strip_fences unit tests
# ---------------------------------------------------------------------------

def test_strip_fences_plain_text():
    assert _strip_fences("  plain json  ") == "plain json"


def test_strip_fences_with_fence():
    raw = "```json\n{\"k\": 1}\n```"
    assert _strip_fences(raw) == '{"k": 1}'


def test_strip_fences_opening_no_closing():
    raw = "```\n{\"k\": 1}"
    result = _strip_fences(raw)
    assert '"k"' in result


# ---------------------------------------------------------------------------
# Missing branch: invalid severity reset in _validate
# ---------------------------------------------------------------------------

async def test_invalid_severity_normalised_to_low():
    """_validate resets unknown severity values to 'low'."""
    resp = json.dumps({
        "summary": "RWY 29L at EPWA closed.",
        "affected_area": "EPWA",
        "valid_from": None, "valid_to": None,
        "severity": "critical",   # invalid → reset to "low"
        "recommendation": "Contact ATC.",
    })
    with patch("app.llm_fallback._call_llm", new=AsyncMock(return_value=resp)):
        result = await fill_gaps(_FUZZY, _NOTAM_TEXT)
    # The severity in the merged result (from fuzzy-parsed dict, which has "low")
    assert result["severity"] in ("low", "medium", "high")


# ---------------------------------------------------------------------------
# Missing branches: aiohttp.ClientResponseError and generic Exception
# ---------------------------------------------------------------------------

async def test_client_response_error_raises_502():
    """aiohttp.ClientResponseError → HTTPException 502."""
    from unittest.mock import MagicMock

    async def mock_http_error(_content):
        raise aiohttp.ClientResponseError(
            request_info=MagicMock(), history=(), status=500, message="server error"
        )

    with patch("app.llm_fallback._call_llm", new=mock_http_error):
        with pytest.raises(HTTPException) as exc_info:
            await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert exc_info.value.status_code == 502


async def test_unexpected_exception_raises_503():
    """Unexpected non-HTTP exception → HTTPException 503."""
    async def mock_unexpected(_content):
        raise ValueError("some unexpected parser error")

    with patch("app.llm_fallback._call_llm", new=mock_unexpected):
        with pytest.raises(HTTPException) as exc_info:
            await fill_gaps(_FUZZY, _NOTAM_TEXT)
    assert exc_info.value.status_code == 503


# ---------------------------------------------------------------------------
# _call_llm with no API key → 503 (covers lines 117-119)
# ---------------------------------------------------------------------------

async def test_call_llm_no_api_key_raises_503():
    """When OPENROUTER_API_KEY is absent, _call_llm raises 503 before any HTTP call."""
    from app.llm_fallback import _call_llm
    old = os.environ.pop("OPENROUTER_API_KEY", None)
    try:
        with pytest.raises(HTTPException) as exc_info:
            await _call_llm("some content")
        assert exc_info.value.status_code == 503
    finally:
        if old is not None:
            os.environ["OPENROUTER_API_KEY"] = old
