from __future__ import annotations

import json
import logging
from pathlib import Path

import aiohttp

logger = logging.getLogger(__name__)

_AVWX_URL = "https://aviationweather.gov/api/data/notam"
_SAMPLE_PATH = Path(__file__).parent.parent.parent / "sample_notams.json"


async def fetch_notams(icao: str) -> list[str]:
    try:
        return await _fetch_from_api(icao)
    except Exception as exc:
        logger.warning("aviationweather.gov fetch failed for %s: %s — using sample data", icao, exc)
        return _load_sample_notams()


async def _fetch_from_api(icao: str) -> list[str]:
    params = {"format": "json", "icaos": icao}
    async with aiohttp.ClientSession() as session:
        async with session.get(
            _AVWX_URL,
            params=params,
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json(content_type=None)

    if not isinstance(data, list) or not data:
        return []

    texts: list[str] = []
    for item in data:
        text = (
            item.get("notamText")
            or item.get("text")
            or item.get("message")
            or ""
        )
        if text:
            texts.append(text.strip())

    return texts


def _load_sample_notams() -> list[str]:
    if not _SAMPLE_PATH.exists():
        return []
    with _SAMPLE_PATH.open() as f:
        samples = json.load(f)
    return [s["text"] for s in samples if "text" in s]
