# API Contract

## POST /translate

### Request
```json
{
  "notam_text": "string | null",
  "icao":       "string | null",
  "language":   "en | pl | de | fr | es | it | pt | nl | cs | sk | hu | ro | uk | ru | tr"
}
```
- Exactly one of `notam_text` or `icao` required (422 otherwise).
- `language` defaults to `"en"`.
- `notam_text` max length: 10 000 characters (422 if exceeded).
- `icao` must match `^[A-Z]{4}$` (422 otherwise).
- `notam_text` is stripped of leading/trailing whitespace; reject if empty after strip.

### Response 200
```json
{
  "summary":        "string",
  "affected_area":  "string",
  "valid_from":     "ISO 8601 | null",
  "valid_to":       "ISO 8601 | null",
  "abbreviations":  [{"term": "string", "meaning": "string"}],
  "severity":       "low | medium | high",
  "recommendation": "string",
  "share_id":       "string (8 chars)",
  "original_notam": "string",
  "cached":         "boolean",
  "parse_method":   "exact | fuzzy | llm"
}
```

### Processing Flow
1. If `icao` provided: fetch from aviationweather.gov → translate first result.
2. Generate `share_id = SHA256(notam_text + ":" + language)[:8]`.
3. Check DynamoDB cache by `share_id`.
4. Cache hit → return with `cached: true`.
5. Cache miss → run parser pipeline → fill templates → translate if needed.
6. Store in DynamoDB → return with `cached: false`.

---

## GET /notam/{share_id}

Returns same response schema as `/translate`.
`share_id`: 8 alphanumeric characters.
`404` if not found or TTL expired.

---

## GET /health

```json
{"status": "ok"}
```
Used by CI and load balancer. Always returns 200.

---

## Error Responses

All errors return:
```json
{"detail": "<message from message library>"}
```

See `messages/error_codes.md` for all codes and messages.
