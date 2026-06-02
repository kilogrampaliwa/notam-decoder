# Docker Configuration

## Dockerfile (multi-stage)
Two stages in one file, selected via `--target`:

```dockerfile
# ── Stage: local (uvicorn dev server) ─────────────────────────────────────────
FROM python:3.11-slim AS local

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/         ./app/
COPY templates/   ./templates/
COPY library/     ./library/
COPY sample_notams.json .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]


# ── Stage: lambda (AWS Lambda container) ──────────────────────────────────────
FROM public.ecr.aws/lambda/python:3.11 AS lambda

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/         ./app/
COPY templates/   ./templates/
COPY library/     ./library/
COPY sample_notams.json .

CMD ["app.main.handler"]
```

### Build commands
```bash
# Local development
docker build --target local -t notam-decoder:local .

# AWS Lambda
docker build --target lambda -t notam-decoder:lambda .
```

## docker-compose.yml
Three services:

### backend
- Image: local stage
- Port: 8000:8000
- Env: from `.env` file
- Depends on: `dynamodb-local`

### dynamodb-local
- Image: `amazon/dynamodb-local:latest`
- Port: 8001:8000
- Command: `-jar DynamoDBLocal.jar -sharedDb -inMemory`

### dynamodb-setup
- Image: `amazon/aws-cli`
- Depends on: `dynamodb-local`
- Restart: `on-failure`
- Command: creates `NotamCache` table on first start:
```bash
aws dynamodb create-table \
  --table-name NotamCache \
  --attribute-definitions AttributeName=share_id,AttributeType=S \
  --key-schema AttributeName=share_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --endpoint-url http://dynamodb-local:8000
```
- Environment: `AWS_ACCESS_KEY_ID=local`, `AWS_SECRET_ACCESS_KEY=local`, `AWS_DEFAULT_REGION=eu-central-1`

## .env.example
```
OPENROUTER_API_KEY=
OPENROUTER_MODEL=meta-llama/llama-3.3-70b-instruct:free
DYNAMODB_TABLE=NotamCache
AWS_REGION=eu-central-1
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
ALLOWED_ORIGIN=http://localhost:5173
```

## frontend/.env.example
```
VITE_API_URL=http://localhost:8000
```

## Local Dev Quick Start
```bash
# Backend
cd backend
cp .env.example .env
# Fill in OPENROUTER_API_KEY
docker compose up --build

# Frontend (separate terminal)
cd frontend
cp .env.example .env
npm install
npm run dev
```
API: http://localhost:8000
UI:  http://localhost:5173
DynamoDB local: http://localhost:8001
