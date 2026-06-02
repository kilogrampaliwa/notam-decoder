"""
Tests for app/cache.py.

DynamoDB tests mock _ddb_get/_ddb_set at the module level so no boto3/AWS
calls are ever made from within the thread-pool executor.
"""
import asyncio

import pytest
from freezegun import freeze_time
from unittest.mock import patch

import app.cache as cache_mod
from app.cache import cache_get, cache_set


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setattr(cache_mod, "_USE_DYNAMODB", False)
    cache_mod._local.clear()
    yield
    cache_mod._local.clear()


# ---------------------------------------------------------------------------
# In-memory happy path
# ---------------------------------------------------------------------------

async def test_set_then_get_returns_data():
    data = {"summary": "Runway closed.", "severity": "high"}
    await cache_set("abc123", data)
    result = await cache_get("abc123")
    assert result == data


async def test_get_unknown_key_returns_none():
    assert await cache_get("no_such_key") is None


async def test_set_overwrites_existing():
    await cache_set("key1", {"v": 1})
    await cache_set("key1", {"v": 2})
    assert (await cache_get("key1")) == {"v": 2}


# ---------------------------------------------------------------------------
# TTL expiry (freeze_time patches time.time())
# ---------------------------------------------------------------------------

async def test_ttl_expired_after_25_hours():
    with freeze_time("2025-01-01 12:00:00"):
        await cache_set("ttl_key", {"summary": "test"})

    with freeze_time("2025-01-02 13:30:00"):   # 25.5 hours later
        result = await cache_get("ttl_key")

    assert result is None


async def test_ttl_not_expired_after_23_hours():
    with freeze_time("2025-01-01 12:00:00"):
        await cache_set("live_key", {"summary": "test"})

    with freeze_time("2025-01-02 10:30:00"):   # 22.5 hours later
        result = await cache_get("live_key")

    assert result == {"summary": "test"}


# ---------------------------------------------------------------------------
# DynamoDB error paths
# Mock _ddb_get/_ddb_set so the thread pool never touches boto3.
# ---------------------------------------------------------------------------

async def test_dynamodb_error_on_get_returns_none(monkeypatch):
    monkeypatch.setattr(cache_mod, "_USE_DYNAMODB", True)

    def failing_get(_share_id):
        raise RuntimeError("DynamoDB unavailable")

    monkeypatch.setattr(cache_mod, "_ddb_get", failing_get)
    result = await cache_get("any")
    assert result is None


async def test_dynamodb_error_on_set_does_not_raise(monkeypatch):
    monkeypatch.setattr(cache_mod, "_USE_DYNAMODB", True)

    def failing_set(_share_id, _data):
        raise RuntimeError("DynamoDB unavailable")

    monkeypatch.setattr(cache_mod, "_ddb_set", failing_set)
    await cache_set("any", {"v": 1})   # must not raise


async def test_dynamodb_timeout_on_get_returns_none(monkeypatch):
    """asyncio.TimeoutError from wait_for → logs warning, returns None."""
    monkeypatch.setattr(cache_mod, "_USE_DYNAMODB", True)
    # _ddb_get is a no-op so the thread finishes immediately; we force
    # asyncio.wait_for to raise TimeoutError to test that branch.
    monkeypatch.setattr(cache_mod, "_ddb_get", lambda _: None)

    import asyncio as _asyncio

    async def mock_wait_for(coro, timeout):
        raise asyncio.TimeoutError()

    monkeypatch.setattr(_asyncio, "wait_for", mock_wait_for)
    result = await cache_get("any")
    assert result is None


async def test_dynamodb_timeout_on_set_does_not_raise(monkeypatch):
    monkeypatch.setattr(cache_mod, "_USE_DYNAMODB", True)
    monkeypatch.setattr(cache_mod, "_ddb_set", lambda *_: None)

    import asyncio as _asyncio

    async def mock_wait_for(coro, timeout):
        raise asyncio.TimeoutError()

    monkeypatch.setattr(_asyncio, "wait_for", mock_wait_for)
    await cache_set("any", {"v": 1})   # must not raise


# ---------------------------------------------------------------------------
# Direct tests of _ddb_get / _ddb_set (covers the DynamoDB function bodies)
# ---------------------------------------------------------------------------

def test_ddb_get_cache_hit():
    import json as _json
    import time as _time
    from unittest.mock import MagicMock, patch
    from app.cache import _ddb_get

    mock_item = {
        "share_id": "abc",
        "data": _json.dumps({"summary": "test", "severity": "high"}),
        "expires_at": str(int(_time.time()) + 3600),
    }
    mock_table = MagicMock()
    mock_table.get_item.return_value = {"Item": mock_item}
    mock_resource = MagicMock()
    mock_resource.Table.return_value = mock_table

    with patch("boto3.resource", return_value=mock_resource):
        result = _ddb_get("abc")

    assert result == {"summary": "test", "severity": "high"}


def test_ddb_get_cache_miss_no_item():
    from unittest.mock import MagicMock, patch
    from app.cache import _ddb_get

    mock_table = MagicMock()
    mock_table.get_item.return_value = {}   # no "Item" key
    mock_resource = MagicMock()
    mock_resource.Table.return_value = mock_table

    with patch("boto3.resource", return_value=mock_resource):
        result = _ddb_get("missing_key")

    assert result is None


def test_ddb_get_expired_item():
    import json as _json
    import time as _time
    from unittest.mock import MagicMock, patch
    from app.cache import _ddb_get

    mock_item = {
        "share_id": "old",
        "data": _json.dumps({"summary": "stale"}),
        "expires_at": str(int(_time.time()) - 3600),  # 1 hour in the past
    }
    mock_table = MagicMock()
    mock_table.get_item.return_value = {"Item": mock_item}
    mock_resource = MagicMock()
    mock_resource.Table.return_value = mock_table

    with patch("boto3.resource", return_value=mock_resource):
        result = _ddb_get("old")

    assert result is None


def test_ddb_get_exception_returns_none():
    """Exception inside the try block is swallowed; None is returned."""
    from unittest.mock import MagicMock, patch
    from app.cache import _ddb_get

    mock_table = MagicMock()
    mock_table.get_item.side_effect = RuntimeError("connection refused")
    mock_resource = MagicMock()
    mock_resource.Table.return_value = mock_table

    with patch("boto3.resource", return_value=mock_resource):
        result = _ddb_get("any")

    assert result is None


def test_ddb_set_success():
    from unittest.mock import MagicMock, patch
    from app.cache import _ddb_set

    mock_table = MagicMock()
    mock_resource = MagicMock()
    mock_resource.Table.return_value = mock_table

    with patch("boto3.resource", return_value=mock_resource):
        _ddb_set("abc", {"summary": "test"})   # must not raise

    mock_table.put_item.assert_called_once()


def test_ddb_set_exception_swallowed():
    """Exception inside the try block is swallowed; nothing raised."""
    from unittest.mock import MagicMock, patch
    from app.cache import _ddb_set

    mock_table = MagicMock()
    mock_table.put_item.side_effect = RuntimeError("connection refused")
    mock_resource = MagicMock()
    mock_resource.Table.return_value = mock_table

    with patch("boto3.resource", return_value=mock_resource):
        _ddb_set("any", {"v": 1})   # must not raise
