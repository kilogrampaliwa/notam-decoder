# Testing Specification

## Tools
- `pytest` + `pytest-asyncio` (async tests)
- `httpx.AsyncClient` / `TestClient` for API integration tests
- `pytest-mock` / `unittest.mock` for all external calls
- `freezegun` for TTL and timestamp tests
- `pytest-cov` for coverage reporting

## Coverage Targets
| Module | Target |
|---|---|
| `parser/deterministic.py` | 100% |
| `parser/fuzzy.py` | 100% |
| `services/ai_translator.py` | ≥ 90% |
| `services/notam_fetcher.py` | ≥ 90% |
| `services/cache.py` | ≥ 90% |
| `app/main.py` | ≥ 90% |
| `app/security.py` (rate limiting, sanitization) | ≥ 90% |
| Overall | ≥ 90% |
| Excluded | `library/*.json`, `messages.py` constants, `__init__.py` |

CI gate: `pytest --cov=app --cov-fail-under=90` — build fails below threshold.

---

## Test Scenarios

### Deterministic Parser (`test_parser_deterministic.py`)
- [ ] Full valid NOTAM → all fields extracted, `parse_method = "exact"`
- [ ] Runway closure (QMRLC) → `severity = "high"`, `template_key = "runway_closed"`
- [ ] ILS outage (QILXX) → `severity = "high"`, `template_key = "ils_unserviceable"`
- [ ] Frequency change (QSCXX) → `severity = "medium"`, `template_key = "freq_change"`
- [ ] Bird activity (QFAHX) → `severity = "low"`, `template_key = "bird_activity"`
- [ ] `C) PERM` → `valid_to = None`
- [ ] Missing optional fields (D, F, G) → `None`, no error raised
- [ ] Unknown Q-code → `template_key = "generic"`, `severity = "low"`
- [ ] Malformed Q-line (wrong field count) → returns `None` (triggers fuzzy)

### Fuzzy Parser (`test_parser_fuzzy.py`)
- [ ] Backslash delimiters → Q-code and ICAO extracted correctly
- [ ] Mixed delimiters (`/ \ { |`) → key fields extracted
- [ ] Q-code surrounded by garbage chars → extracted via pattern
- [ ] Two 10-digit sequences → first = valid_from, second = valid_to
- [ ] Confidence score ≥ 60 → `parse_method = "fuzzy"` returned
- [ ] Confidence score < 60 → returns `None` with `fuzzy_gaps` list (triggers LLM)
- [ ] `parse_method = "fuzzy"` in output

### LLM Fallback (`test_ai_translator.py`)
- [ ] Only `fuzzy_gaps` fields sent to LLM (not full NOTAM if already parsed)
- [ ] Valid LLM response → merged with fuzzy-extracted fields correctly
- [ ] Malformed JSON on first attempt → retries once → success
- [ ] Malformed JSON on both attempts → raises `RuntimeError` → 502
- [ ] LLM returns facility not present in input → rejected → 502 `AI_HALLUCINATION`
- [ ] LLM timeout (15s exceeded) → 504
- [ ] LLM returns HTTP 429 → propagated as 429 `RATE_LIMIT_AI`
- [ ] `parse_method = "llm"` in merged output

### Translation (`test_translation.py`)
- [ ] `language = "en"` → no LLM call made, English returned as-is
- [ ] `language = "pl"` → LLM called with only `summary`, `affected_area`, `recommendation`
- [ ] Runway designator in summary preserved exactly after translation
- [ ] ICAO code preserved in `affected_area` after translation
- [ ] Frequency value preserved after translation
- [ ] Translation LLM failure → English original returned, `X-Translation-Failed: true` header set
- [ ] All 14 non-EN languages accepted without error

### API Integration (`test_main.py`)
- [ ] `POST /translate` with `notam_text` → 200, full response schema
- [ ] `POST /translate` with `icao` → fetches NOTAMs, translates first result
- [ ] `POST /translate` cache hit → `cached: true`, no parser or LLM called
- [ ] `GET /notam/{share_id}` valid → returns cached result
- [ ] `GET /notam/xxxxxxxx` not found → 404 `NOT_FOUND_SHARE`
- [ ] Both `notam_text` and `icao` provided → 422 `VALIDATION_BOTH`
- [ ] Neither provided → 422 `VALIDATION_EMPTY`
- [ ] `notam_text` > 10 000 chars → 422 `VALIDATION_TOO_LONG`
- [ ] Invalid ICAO (3 chars) → 422 `VALIDATION_ICAO_FORMAT`
- [ ] Invalid language code → 422 `VALIDATION_LANGUAGE`
- [ ] `GET /health` → 200 `{"status": "ok"}`

### Caching (`test_cache.py`)
- [ ] `cache_set` → `cache_get` returns same data
- [ ] TTL expired (freezegun: advance 25h) → `cache_get` returns `None`
- [ ] DynamoDB unavailable → falls back to in-memory cache transparently
- [ ] DynamoDB timeout (mock 6s response) → logs warning, request completes without cache

### Rate Limiting (`test_rate_limit.py`)
- [ ] 15 requests from same IP → all succeed
- [ ] 16th request from same IP → 429 `RATE_LIMIT_USER`
- [ ] 3 LLM requests from same IP → all trigger LLM
- [ ] 4th LLM request from same IP → 429 `RATE_LIMIT_AI` before LLM is called
- [ ] Requests from different IPs → separate counters, no interference

### Security (`test_security.py`)
- [ ] `notam_text` with null bytes → stripped silently
- [ ] `notam_text` with prompt injection phrase → sanitized before LLM call
- [ ] ICAO with digits → 422
- [ ] `notam_text` with control characters → stripped
- [ ] CORS: allowed origin header → passes through
- [ ] CORS: disallowed origin → rejected

### NOTAM Fetcher (`test_notam_fetcher.py`)
- [ ] aviationweather.gov returns 2 NOTAMs → first text returned
- [ ] aviationweather.gov timeout → sample data returned, no error raised
- [ ] aviationweather.gov returns empty list → empty list returned → 404

### Message Library (`test_messages.py`)
- [ ] All keys in `messages.py` are used in at least one route handler or service
- [ ] No hardcoded strings in route handlers (grep check)
