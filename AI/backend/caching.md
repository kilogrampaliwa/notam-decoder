# Caching — DynamoDB

## Table Definition
- Name: `NotamCache` (override via `DYNAMODB_TABLE` env var)
- Partition key: `share_id` (String)
- TTL attribute: `expires_at` (Number — Unix timestamp in seconds)
- No sort key needed.

## share_id Generation
```python
import hashlib
def make_share_id(notam_text: str, language: str) -> str:
    return hashlib.sha256(f"{notam_text}:{language}".encode()).hexdigest()[:8]
```
Cache is language-specific: same NOTAM in EN and PL = two separate entries.

## Operations

### cache_get(share_id) → dict | None
1. `GetItem` by `share_id`.
2. If item missing → return `None`.
3. Check `expires_at > time.time()` — DynamoDB TTL deletion may lag up to 48h.
4. Return `None` if expired.
5. Return stored `data` dict.

### cache_set(share_id, data) → None
1. Serialize `data` to JSON-safe dict.
2. `PutItem` with:
   - `share_id`: the 8-char key
   - `data`: full response dict (all response fields except `cached`)
   - `expires_at`: `int(time.time()) + 86400` (24h TTL)

## Local Development Fallback
If `AWS_ACCESS_KEY_ID` is not set in environment → use in-memory dict, same interface:
```python
_cache: dict[str, tuple[dict, float]] = {}

def cache_get(share_id):
    entry = _cache.get(share_id)
    if not entry: return None
    data, expires_at = entry
    if time.time() > expires_at:
        del _cache[share_id]
        return None
    return data

def cache_set(share_id, data):
    _cache[share_id] = (data, time.time() + 86400)
```

## Timeout & Error Handling
- All DynamoDB calls: 5s timeout.
- On timeout or `ClientError` → log warning with `request_id`, continue without cache.
- Never fail the request due to cache unavailability.
- Log: `cache_miss` / `cache_hit` / `cache_error` with `share_id`.
