from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any

logger = logging.getLogger(__name__)

_TABLE_NAME = os.environ.get("DYNAMODB_TABLE", "NotamCache")
_TTL = 86_400       # 24 hours in seconds
_DDB_TIMEOUT = 5.0  # seconds

# Use DynamoDB when AWS credentials are present, in-memory otherwise.
_USE_DYNAMODB = bool(os.environ.get("AWS_ACCESS_KEY_ID"))

# ── Local (in-memory) fallback ────────────────────────────────────────────────

_local: dict[str, tuple[dict, float]] = {}


def _local_get(share_id: str) -> dict | None:
    entry = _local.get(share_id)
    if entry is None:
        logger.debug("cache_miss share_id=%s", share_id)
        return None
    data, expires_at = entry
    if time.time() > expires_at:
        del _local[share_id]
        logger.debug("cache_miss (expired) share_id=%s", share_id)
        return None
    logger.debug("cache_hit share_id=%s", share_id)
    return data


def _local_set(share_id: str, data: dict) -> None:
    _local[share_id] = (data, time.time() + _TTL)
    logger.debug("cache_set share_id=%s", share_id)


# ── DynamoDB helpers (called in thread executor) ──────────────────────────────

def _ddb_get(share_id: str) -> dict | None:
    import boto3  # imported lazily — not installed in local dev
    resource = boto3.resource(
        "dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1")
    )
    table = resource.Table(_TABLE_NAME)
    try:
        resp = table.get_item(Key={"share_id": share_id})
        item = resp.get("Item")
        if not item:
            logger.info("cache_miss share_id=%s", share_id)
            return None
        if int(item.get("expires_at", 0)) < int(time.time()):
            logger.info("cache_miss (expired) share_id=%s", share_id)
            return None
        logger.info("cache_hit share_id=%s", share_id)
        return json.loads(item["data"])
    except Exception as exc:
        logger.warning("cache_error share_id=%s: %s", share_id, exc)
        return None


def _ddb_set(share_id: str, data: dict) -> None:
    import boto3
    resource = boto3.resource(
        "dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1")
    )
    table = resource.Table(_TABLE_NAME)
    try:
        table.put_item(Item={
            "share_id": share_id,
            "data": json.dumps(data, default=str),
            "expires_at": int(time.time()) + _TTL,
        })
        logger.info("cache_set share_id=%s", share_id)
    except Exception as exc:
        logger.warning("cache_error share_id=%s: %s", share_id, exc)


# ── Public async API ──────────────────────────────────────────────────────────

async def cache_get(share_id: str) -> dict[str, Any] | None:
    """Return cached response dict, or None on miss / error."""
    if not _USE_DYNAMODB:
        return _local_get(share_id)
    try:
        loop = asyncio.get_running_loop()
        return await asyncio.wait_for(
            loop.run_in_executor(None, _ddb_get, share_id),
            timeout=_DDB_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.warning("cache_get timeout share_id=%s", share_id)
        return None
    except Exception as exc:
        logger.warning("cache_get error share_id=%s: %s", share_id, exc)
        return None


async def cache_set(share_id: str, data: dict[str, Any]) -> None:
    """Persist response dict. Never raises — cache errors are non-fatal."""
    if not _USE_DYNAMODB:
        _local_set(share_id, data)
        return
    try:
        loop = asyncio.get_running_loop()
        await asyncio.wait_for(
            loop.run_in_executor(None, _ddb_set, share_id, data),
            timeout=_DDB_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.warning("cache_set timeout share_id=%s", share_id)
    except Exception as exc:
        logger.warning("cache_set error share_id=%s: %s", share_id, exc)
