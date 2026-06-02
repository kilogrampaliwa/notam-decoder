"""
Tests for the in-memory sliding-window rate limiter in app/security.py.

Unit tests drive RateLimiter directly; the API-level 429 test is in test_main.py.
"""
import time

import pytest

from app.security import RateLimiter


@pytest.fixture
def lim():
    return RateLimiter()


# ---------------------------------------------------------------------------
# General rate limit
# ---------------------------------------------------------------------------

def test_15_general_requests_all_succeed(lim):
    for _ in range(15):
        assert lim.allow_general("1.1.1.1") is True


def test_16th_general_request_blocked(lim):
    for _ in range(15):
        lim.allow_general("1.1.1.1")
    assert lim.allow_general("1.1.1.1") is False


def test_general_limit_different_ips_independent(lim):
    for _ in range(15):
        lim.allow_general("1.1.1.1")
    # A different IP has a fresh counter
    assert lim.allow_general("2.2.2.2") is True


# ---------------------------------------------------------------------------
# LLM rate limit
# ---------------------------------------------------------------------------

def test_3_llm_requests_all_succeed(lim):
    for _ in range(3):
        assert lim.allow_llm("1.1.1.1") is True


def test_4th_llm_request_blocked(lim):
    for _ in range(3):
        lim.allow_llm("1.1.1.1")
    assert lim.allow_llm("1.1.1.1") is False


def test_llm_limit_different_ips_independent(lim):
    for _ in range(3):
        lim.allow_llm("1.1.1.1")
    assert lim.allow_llm("9.9.9.9") is True


# ---------------------------------------------------------------------------
# Sliding window: old timestamps are pruned
# ---------------------------------------------------------------------------

def test_general_window_prunes_old_timestamps(lim, monkeypatch):
    """Requests outside the 60-second window don't count."""
    # Inject timestamps 120 seconds in the past
    past = time.monotonic() - 120
    lim._general["1.1.1.1"] = [past] * 15
    # The next request should succeed because all old timestamps are pruned
    assert lim.allow_general("1.1.1.1") is True


def test_llm_window_prunes_old_timestamps(lim, monkeypatch):
    past = time.monotonic() - 120
    lim._llm["1.1.1.1"] = [past] * 3
    assert lim.allow_llm("1.1.1.1") is True


# ---------------------------------------------------------------------------
# Thread-safety smoke test (not exhaustive)
# ---------------------------------------------------------------------------

def test_concurrent_increments_do_not_exceed_limit(lim):
    import threading

    results = []

    def do_request():
        results.append(lim.allow_general("3.3.3.3"))

    threads = [threading.Thread(target=do_request) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    allowed = sum(1 for r in results if r)
    blocked = sum(1 for r in results if not r)
    assert allowed == 15
    assert blocked == 5
