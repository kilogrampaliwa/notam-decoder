# NOTAM Decoder — Project Specification

## Goal
Portfolio-quality web app that decodes aviation NOTAMs into plain language.
Target: pilots, dispatchers, and recruiters reviewing the project.

## Architecture: Parser-First Pipeline
```
NOTAM input
  → Deterministic parser    (exact format match)       → parse_method: "exact"
  → Fuzzy parser            (malformed input fallback)  → parse_method: "fuzzy"
  → LLM fallback            (last resort, gaps only)    → parse_method: "llm"
  → Jinja template fill     (pre-written EN responses)
  → Translation via LLM     (only if language ≠ EN)
  → Response to frontend
```

`parse_method` is returned in every response. Frontend shows a warning for `fuzzy` and `llm`.

## Tech Stack
| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI, aiohttp, Jinja2 |
| Parser | Custom deterministic + fuzzy (see `parser/`) |
| AI | OpenRouter — cheapest available model, fallback only |
| Frontend | React 18, Vite, TailwindCSS — English only |
| Database | AWS DynamoDB (24h TTL cache) |
| Hosting | AWS Lambda (container) + API Gateway + S3 + CloudFront |
| CI/CD | GitHub Actions |

## Budget
AWS free tier throughout. LLM cost near-zero (fallback only). Target: $0/month.
See `infrastructure/aws_deploy.md` for cost breakdown.

## Timeouts
| Service | Timeout |
|---|---|
| aviationweather.gov | 10s |
| LLM (any call) | 15s |
| DynamoDB | 5s |
| API Gateway hard limit | 29s — all calls must complete within this |

## Languages
- Frontend UI: English only.
- Response language: EN (default), PL, DE, FR, ES, IT, PT, NL, CS, SK, HU, RO, UK, RU, TR.
- Default: `navigator.language` if in supported list, else `en`.
- No LLM translation call for `en`.

## Implementation Order
1. Message library (`messages/`) + Q-code/abbreviation dictionary (`library/`)
2. Deterministic parser → `parser/deterministic.md`
3. Jinja templates + response library → `templates/`
4. Fuzzy parser → `parser/fuzzy.md`
5. Backend API, security, caching → `backend/`
6. LLM fallback → `ml/llm_fallback.md`
7. Translation pipeline → `ml/translation.md`
8. Frontend → `frontend/`
9. Tests (90% overall, 100% parser) → `testing/test_spec.md`
10. Docker + local dev → `infrastructure/docker.md`
11. AWS deploy + CI/CD → `infrastructure/`
12. README

## Specialized Specs
- `parser/` — three parsing layers
- `templates/` — Jinja templates and pre-written response sentences
- `backend/` — API contract, security, caching
- `ml/` — LLM fallback (parser gaps) and translation pipeline (OpenRouter)
- `frontend/` — UI components, language selector, history
- `messages/` — all user-facing strings (errors, warnings, info)
- `library/` — Q-code reference and abbreviation dictionary data
- `testing/` — test scenarios and coverage requirements
- `infrastructure/` — Docker, AWS SAM, GitHub Actions
