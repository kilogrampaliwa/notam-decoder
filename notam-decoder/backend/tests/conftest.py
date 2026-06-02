import pytest
from httpx import AsyncClient, ASGITransport

import app.cache as cache_mod
from app.main import app
from app.security import rate_limiter

# A well-formed ICAO NOTAM that parses deterministically (no LLM needed).
SAMPLE_NOTAM = (
    "A1234/25 NOTAMN\n"
    "Q) EPWW/QMRLC/IV/NBO/A/000/999/5213N02100E005\n"
    "A) EPWA\n"
    "B) 2502010600\n"
    "C) 2502011800\n"
    "E) RWY 29L/11R CLSD FOR MAINTENANCE WORK."
)


@pytest.fixture(autouse=True)
def reset_state():
    """Clear in-memory cache and rate-limiter counters before and after each test."""
    cache_mod._local.clear()
    rate_limiter._general.clear()
    rate_limiter._llm.clear()
    yield
    cache_mod._local.clear()
    rate_limiter._general.clear()
    rate_limiter._llm.clear()


@pytest.fixture
async def client():
    """Async httpx client wired directly to the FastAPI app."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"x-forwarded-for": "1.2.3.4"},
    ) as ac:
        yield ac
