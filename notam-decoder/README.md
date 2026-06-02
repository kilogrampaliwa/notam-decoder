# NOTAM Decoder & Explainer

> **[Demo GIF — add after first working run]**

NOTAMs (Notices to Airmen) are written in dense aviation shorthand that takes years of experience to read fluently. This tool decodes any NOTAM into plain language instantly — with severity classification, inline abbreviation tooltips, and shareable links.

---

## Features

- Paste a raw NOTAM or enter an ICAO airport code to fetch live NOTAMs
- Plain-language summary in 15 languages (EN, PL, DE, FR, ES, IT, PT, NL, CS, SK, HU, RO, UK, RU, TR)
- Severity badge: High / Medium / Low
- Inline abbreviation tooltips in the original NOTAM text
- Shareable permalink for every decoded NOTAM
- Parse method indicator — flags when AI was used vs. deterministic parsing
- Pre-loaded examples — no ICAO knowledge needed to demo

## Architecture: Parser-First Pipeline

```
NOTAM input
  → Deterministic parser    (exact ICAO format match)    → parse_method: "exact"
  → Fuzzy parser            (malformed / partial input)  → parse_method: "fuzzy"
  → LLM fallback            (last resort, gaps only)     → parse_method: "llm"
  → Jinja template fill     (pre-written EN responses)
  → Translation via LLM     (only when language ≠ EN)
  → Response to frontend
```

The LLM is a last resort, not the first call. Most NOTAMs decode deterministically with zero AI cost.

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI, aiohttp, Jinja2 |
| Parser | 3-layer: deterministic → fuzzy → LLM (OpenRouter / Llama 3.3 70B) |
| Frontend | React 18, Vite, TailwindCSS |
| Caching | In-memory (dev) / AWS DynamoDB (prod, 24h TTL) |
| Deploy | AWS Lambda (container image) + API Gateway + S3 + CloudFront |
| CI/CD | GitHub Actions — lint → type check → security scan → tests → deploy |

## Local Development

### Prerequisites

- Docker Desktop
- Node.js 20+
- An [OpenRouter](https://openrouter.ai) API key (free tier available)

### Backend

```bash
cd backend
cp .env.example .env
# Add your OPENROUTER_API_KEY to .env
docker compose up --build
```

- API: http://localhost:8000
- DynamoDB local: http://localhost:8001

The `dynamodb-setup` container creates the `NotamCache` table automatically on first start.

### Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

- UI: http://localhost:5173

## Running Tests

```bash
cd backend
pip install -r requirements.txt
pytest --cov=app --cov-fail-under=90 --cov-report=term-missing
```

194 tests, 96% coverage. CI gate: 90%.

## Environment Variables

### Backend (`.env` / Lambda environment)

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes | OpenRouter API key |
| `OPENROUTER_MODEL` | No | Model ID (default: `meta-llama/llama-3.3-70b-instruct:free`) |
| `DYNAMODB_TABLE` | No | DynamoDB table name (default: `NotamCache`) |
| `AWS_REGION` | No | AWS region (default: `eu-central-1`) |
| `AWS_ACCESS_KEY_ID` | Prod | IAM credentials |
| `AWS_SECRET_ACCESS_KEY` | Prod | IAM credentials |
| `ALLOWED_ORIGIN` | No | CORS allowed origin (default: `http://localhost:5173`) |

### Frontend (`.env`)

| Variable | Required | Description |
|---|---|---|
| `VITE_API_URL` | No | Backend URL (default: `http://localhost:8000`) |

## Deployment

### First-time setup

```bash
# 1. Create ECR repository
aws ecr create-repository --repository-name notam-decoder --region eu-central-1

# 2. Build and push Lambda image
docker build --target lambda -t notam-decoder:lambda backend/
aws ecr get-login-password | docker login --username AWS --password-stdin {ACCOUNT}.dkr.ecr.eu-central-1.amazonaws.com
docker tag notam-decoder:lambda {ACCOUNT}.dkr.ecr.eu-central-1.amazonaws.com/notam-decoder:latest
docker push {ACCOUNT}.dkr.ecr.eu-central-1.amazonaws.com/notam-decoder:latest

# 3. Deploy backend (Lambda + API Gateway + DynamoDB)
cd backend
sam deploy --guided    # creates samconfig.toml on first run

# 4. Deploy frontend
cd frontend && npm run build
aws s3 sync dist/ s3://notam-decoder-frontend --delete
# Create a CloudFront distribution pointing at the S3 bucket (OAC, not public)
# Set default root object: index.html; error page: 404 → /index.html, HTTP 200
```

### CI/CD (subsequent deploys)

Push to `main` triggers the GitHub Actions pipeline:

1. Lint (`ruff`)
2. Type check (`mypy --strict`)
3. Security scan (`bandit -ll` + `pip-audit`)
4. Tests (≥90% coverage gate)
5. Docker build (Lambda stage)
6. Push to ECR
7. `sam deploy` (backend)
8. `npm run build` + S3 sync + CloudFront invalidation

**Required GitHub Secrets:** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `ECR_REPOSITORY`, `S3_BUCKET`, `CF_DIST_ID`, `OPENROUTER_API_KEY`, `ALLOWED_ORIGIN`

## Cost

| Service | Free Tier | Est. Monthly Usage | Cost |
|---|---|---|---|
| Lambda | 1M requests, 400K GB-s | ~10K req, ~5K GB-s | $0 |
| API Gateway | 1M requests | ~10K | $0 |
| DynamoDB | 25 GB, 25 WCU/RCU | <1 MB, ~10K ops | $0 |
| ECR | 500 MB | ~200 MB | $0 |
| S3 | 5 GB | <10 MB | $0 |
| CloudFront | 1 TB transfer | <1 GB | $0 |
| OpenRouter | Free tier | ~1K LLM calls | $0 |
| **Total** | | | **$0** |
