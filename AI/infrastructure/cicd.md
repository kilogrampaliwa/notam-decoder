# GitHub Actions CI/CD

## Workflow: `.github/workflows/deploy.yml`
Trigger: push to `main` branch.
Each step blocks on failure — broken code never reaches ECR or AWS.

## Steps

### 1. Checkout
```yaml
- uses: actions/checkout@v4
```

### 2. Python Setup
```yaml
- uses: actions/setup-python@v5
  with: { python-version: "3.11" }
- run: pip install -r backend/requirements.txt
```

### 3. Lint
```yaml
- run: ruff check backend/
```
Fails on any lint error. Config: `pyproject.toml` or `ruff.toml` in `backend/`.

### 4. Type Check
```yaml
- run: mypy backend/app/ --ignore-missing-imports --strict
```
Fails on type errors.

### 5. Security Scan
```yaml
- run: |
    bandit -r backend/app/ -ll         # medium+ severity = fail
    pip-audit -r backend/requirements.txt
```
Fails on medium or high severity issues.

### 6. Tests
```yaml
- run: |
    cd backend
    pytest --cov=app --cov-fail-under=90 --cov-report=term-missing
```
Fails if coverage < 90%.

### 7. Build Docker (Lambda stage)
```yaml
- run: docker build --target lambda -t notam-decoder:lambda backend/
```

### 8. Push to ECR
```yaml
- uses: aws-actions/configure-aws-credentials@v4
  with:
    aws-access-key-id:     ${{ secrets.AWS_ACCESS_KEY_ID }}
    aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
    aws-region:            ${{ secrets.AWS_REGION }}

- uses: aws-actions/amazon-ecr-login@v2

- run: |
    docker tag notam-decoder:lambda ${{ secrets.ECR_REPOSITORY }}:latest
    docker push ${{ secrets.ECR_REPOSITORY }}:latest
```

### 9. SAM Deploy (Backend)
```yaml
- uses: aws-actions/setup-sam@v2
- run: |
    cd backend
    sam deploy \
      --no-confirm-changeset \
      --no-fail-on-empty-changeset \
      --parameter-overrides \
        OpenRouterApiKey=${{ secrets.OPENROUTER_API_KEY }} \
        AllowedOrigin=${{ secrets.ALLOWED_ORIGIN }}
```

### 10. Frontend Build + S3 Sync
```yaml
- uses: actions/setup-node@v4
  with: { node-version: "20" }

- run: |
    cd frontend
    npm ci
    npm run build
    aws s3 sync dist/ s3://${{ secrets.S3_BUCKET }} --delete
    aws cloudfront create-invalidation \
      --distribution-id ${{ secrets.CF_DIST_ID }} \
      --paths "/*"
```

## Required GitHub Secrets
| Secret | Description |
|---|---|
| `AWS_ACCESS_KEY_ID` | IAM user with ECR + SAM + S3 + CloudFront permissions |
| `AWS_SECRET_ACCESS_KEY` | |
| `AWS_REGION` | e.g. `eu-central-1` |
| `ECR_REPOSITORY` | Full ECR URI, e.g. `123456789.dkr.ecr.eu-central-1.amazonaws.com/notam-decoder` |
| `S3_BUCKET` | Frontend S3 bucket name |
| `CF_DIST_ID` | CloudFront distribution ID |
| `OPENROUTER_API_KEY` | |
| `ALLOWED_ORIGIN` | CloudFront domain, e.g. `https://d1234.cloudfront.net` |
