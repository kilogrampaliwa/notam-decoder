"""
Tests for app/services/notam_fetcher.py.

The external aviationweather.gov API is mocked via _fetch_from_api so no
real HTTP calls are made.
"""
import pytest
from unittest.mock import AsyncMock, patch

from app.services.notam_fetcher import fetch_notams, _fetch_from_api


NOTAM_1 = "A1234/25 NOTAMN Q) EPWW/QMRLC/IV/NBO/A/000/999/5213N02100E005 EPWA 2502010600 2502011800 RWY CLSD"
NOTAM_2 = "B5678/25 NOTAMN Q) EPWW/QFAHX/IV/NBO/A/000/999/5213N02100E005 EPWA 2502010600 2502011800 BIRD ACT"


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

async def test_two_notams_both_returned():
    """API returns 2 NOTAMs → both texts included in list."""
    texts = [NOTAM_1, NOTAM_2]
    with patch("app.services.notam_fetcher._fetch_from_api", new=AsyncMock(return_value=texts)):
        result = await fetch_notams("EPWA")

    assert result == texts
    assert result[0] == NOTAM_1


async def test_first_notam_is_first_element():
    with patch("app.services.notam_fetcher._fetch_from_api", new=AsyncMock(return_value=[NOTAM_1, NOTAM_2])):
        result = await fetch_notams("EPWA")
    assert result[0] == NOTAM_1


# ---------------------------------------------------------------------------
# Timeout / failure → sample data returned, no error raised
# ---------------------------------------------------------------------------

async def test_timeout_returns_list_not_raises():
    """Network timeout → fetch_notams returns a list (sample or empty), never raises."""
    import aiohttp
    with patch(
        "app.services.notam_fetcher._fetch_from_api",
        side_effect=aiohttp.ServerTimeoutError(),
    ):
        result = await fetch_notams("EPWA")

    assert isinstance(result, list)  # sample data or []


async def test_generic_error_returns_list_not_raises():
    with patch(
        "app.services.notam_fetcher._fetch_from_api",
        side_effect=RuntimeError("connection refused"),
    ):
        result = await fetch_notams("EPWA")

    assert isinstance(result, list)


# ---------------------------------------------------------------------------
# Empty API response
# ---------------------------------------------------------------------------

async def test_empty_api_response_returns_empty_list():
    with patch("app.services.notam_fetcher._fetch_from_api", new=AsyncMock(return_value=[])):
        result = await fetch_notams("EPWA")
    assert result == []


# ---------------------------------------------------------------------------
# _fetch_from_api parses different field names
# ---------------------------------------------------------------------------

async def test_fetch_from_api_reads_notam_text_field():
    """API items with 'notamText' key are extracted correctly."""
    from unittest.mock import MagicMock
    import aiohttp

    items = [{"notamText": NOTAM_1}, {"notamText": NOTAM_2}]

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json = AsyncMock(return_value=items)
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)

    mock_get = MagicMock()
    mock_get.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_get.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.get = MagicMock(return_value=mock_get)
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    with patch("aiohttp.ClientSession", return_value=mock_session):
        result = await _fetch_from_api("EPWA")

    assert result == [NOTAM_1, NOTAM_2]


async def test_fetch_from_api_non_list_response_returns_empty():
    from unittest.mock import MagicMock

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json = AsyncMock(return_value={"error": "bad"})
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)

    mock_get = MagicMock()
    mock_get.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_get.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.get = MagicMock(return_value=mock_get)
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    with patch("aiohttp.ClientSession", return_value=mock_session):
        result = await _fetch_from_api("EPWA")

    assert result == []
