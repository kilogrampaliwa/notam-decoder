"""
API integration tests for app/main.py.

Uses httpx.AsyncClient with ASGITransport so every request travels through
the real FastAPI middleware stack.  External calls (LLM, NOTAM fetcher) are
mocked where the SAMPLE_NOTAM alone is not sufficient.
"""
import json

import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch

from app.main import app
import app.cache as cache_mod
from app.security import rate_limiter

# The SAMPLE_NOTAM uses QMRLC which deterministic-parses fully; no LLM needed.
SAMPLE_NOTAM = (
    "A1234/25 NOTAMN\n"
    "Q) EPWW/QMRLC/IV/NBO/A/000/999/5213N02100E005\n"
    "A) EPWA\n"
    "B) 2502010600\n"
    "C) 2502011800\n"
    "E) RWY 29L/11R CLSD FOR MAINTENANCE WORK."
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"x-forwarded-for": "10.0.0.1"},
    ) as ac:
        yield ac


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# POST /translate – happy paths
# ---------------------------------------------------------------------------

async def test_translate_notam_text_200(client):
    r = await client.post("/translate", json={"notam_text": SAMPLE_NOTAM})
    assert r.status_code == 200
    data = r.json()
    assert data["parse_method"] in ("exact", "fuzzy", "llm")
    assert data["severity"] in ("low", "medium", "high")
    assert "share_id" in data
    assert "original_notam" in data
    assert data["cached"] is False


async def test_translate_icao_mode(client):
    with patch("app.main.fetch_notams", new=AsyncMock(return_value=[SAMPLE_NOTAM])):
        r = await client.post("/translate", json={"icao": "EPWA"})
    assert r.status_code == 200
    data = r.json()
    assert "share_id" in data


async def test_translate_icao_empty_list_returns_404(client):
    with patch("app.main.fetch_notams", new=AsyncMock(return_value=[])):
        r = await client.post("/translate", json={"icao": "EPWA"})
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

async def test_cache_hit_second_request(client):
    r1 = await client.post("/translate", json={"notam_text": SAMPLE_NOTAM})
    assert r1.status_code == 200
    assert r1.json()["cached"] is False

    r2 = await client.post("/translate", json={"notam_text": SAMPLE_NOTAM})
    assert r2.status_code == 200
    assert r2.json()["cached"] is True


# ---------------------------------------------------------------------------
# GET /notam/{share_id}
# ---------------------------------------------------------------------------

async def test_get_notam_by_share_id(client):
    r1 = await client.post("/translate", json={"notam_text": SAMPLE_NOTAM})
    share_id = r1.json()["share_id"]

    r2 = await client.get(f"/notam/{share_id}")
    assert r2.status_code == 200
    assert r2.json()["share_id"] == share_id
    assert r2.json()["cached"] is True


async def test_get_notam_not_found_returns_404(client):
    r = await client.get("/notam/doesnotexist00")
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Validation errors (422)
# ---------------------------------------------------------------------------

async def test_both_notam_text_and_icao_returns_422(client):
    r = await client.post("/translate", json={"notam_text": "text", "icao": "EPWA"})
    assert r.status_code == 422


async def test_neither_field_returns_422(client):
    r = await client.post("/translate", json={})
    assert r.status_code == 422


async def test_notam_text_too_long_returns_422(client):
    r = await client.post("/translate", json={"notam_text": "A" * 10_001})
    assert r.status_code == 422


async def test_invalid_icao_three_chars_returns_422(client):
    r = await client.post("/translate", json={"icao": "EPW"})
    assert r.status_code == 422


async def test_invalid_language_returns_422(client):
    r = await client.post("/translate", json={"notam_text": SAMPLE_NOTAM, "language": "xx"})
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Translation failure header
# ---------------------------------------------------------------------------

async def test_translation_failed_header_set(client):
    """When translation fails, X-Translation-Failed: true must be in the response."""
    async def fail_translate(parsed, language):
        return parsed, True  # simulate failure

    with patch("app.main.translate_fields", new=fail_translate):
        r = await client.post(
            "/translate",
            json={"notam_text": SAMPLE_NOTAM, "language": "pl"},
        )
    assert r.status_code == 200
    assert r.headers.get("x-translation-failed") == "true"


async def test_no_translation_failed_header_on_success(client):
    r = await client.post("/translate", json={"notam_text": SAMPLE_NOTAM})
    assert r.status_code == 200
    assert "x-translation-failed" not in r.headers


# ---------------------------------------------------------------------------
# Rate limit (429)
# ---------------------------------------------------------------------------

async def test_general_rate_limit_429():
    """16th request from same IP within the window → 429."""
    # Use a unique IP so this test doesn't interfere with other tests.
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"x-forwarded-for": "99.0.0.1"},
    ) as c:
        for _ in range(15):
            await c.post("/translate", json={"notam_text": SAMPLE_NOTAM})
        r = await c.post("/translate", json={"notam_text": SAMPLE_NOTAM})
    assert r.status_code == 429
