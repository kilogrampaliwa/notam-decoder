# AWS Deployment

## Services Used
| Service | Purpose | Free Tier |
|---|---|---|
| Lambda | Backend (container image) | 1M req/month, 400K GB-s |
| API Gateway (HTTP) | Route HTTP → Lambda | 1M req/month |
| DynamoDB | Translation cache | 25 GB, 25 WCU/RCU |
| ECR | Container image registry | 500 MB/month |
| S3 | Frontend static files | 5 GB |
| CloudFront | CDN + HTTPS for frontend | 1 TB transfer |

## SAM Template (`backend/template.yaml`)

### Resources

**NotamDecoderFunction** (Lambda)
- PackageType: Image
- ImageUri: from ECR
- MemorySize: 512 MB
- Timeout: 29s (API Gateway limit)
- Environment variables: `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `DYNAMODB_TABLE`, `AWS_REGION`, `ALLOWED_ORIGIN`

**NotamDecoderApi** (API Gateway HTTP API)
- StageName: `prod`
- CorsConfiguration: `AllowOrigins: [!Ref AllowedOrigin]`
- Routes auto-configured from Lambda events

**NotamCacheTable** (DynamoDB)
- TableName: `NotamCache`
- BillingMode: `PAY_PER_REQUEST`
- AttributeDefinitions: `share_id` (S)
- KeySchema: `share_id` HASH
- TimeToLiveSpecification: AttributeName=`expires_at`, Enabled=true

**LambdaExecutionRole** (IAM)
- Actions: `dynamodb:GetItem`, `dynamodb:PutItem`
- Resource: `NotamCacheTable` ARN only

## Deployment Steps

### First-time setup
```bash
# 1. Create ECR repository
aws ecr create-repository --repository-name notam-decoder --region eu-central-1

# 2. Build Lambda image
docker build --target lambda -t notam-decoder:lambda backend/

# 3. Tag and push to ECR
aws ecr get-login-password | docker login --username AWS --password-stdin {ACCOUNT}.dkr.ecr.eu-central-1.amazonaws.com
docker tag notam-decoder:lambda {ACCOUNT}.dkr.ecr.eu-central-1.amazonaws.com/notam-decoder:latest
docker push {ACCOUNT}.dkr.ecr.eu-central-1.amazonaws.com/notam-decoder:latest

# 4. Deploy backend
cd backend
sam deploy --guided    # creates samconfig.toml, follow prompts

# 5. Build and deploy frontend
cd frontend
npm run build
aws s3 mb s3://notam-decoder-frontend
aws s3 sync dist/ s3://notam-decoder-frontend --delete

# 6. Create CloudFront distribution
# - Origin: S3 bucket (OAC, not public)
# - Default root object: index.html
# - Error page: 404 → /index.html, 200 (SPA routing)
# - Viewer protocol: redirect HTTP to HTTPS
```

### Subsequent deploys
```bash
# Handled by GitHub Actions — see infrastructure/cicd.md
```

## Cost Estimate
| Service | Free Tier | Est. Monthly | Cost |
|---|---|---|---|
| Lambda | 1M req, 400K GB-s | ~10K req, ~5K GB-s | $0 |
| API Gateway | 1M req | ~10K req | $0 |
| DynamoDB | 25 GB, 25 WCU/RCU | <1 MB, ~10K ops | $0 |
| ECR | 500 MB | ~200 MB | $0 |
| S3 | 5 GB | <10 MB | $0 |
| CloudFront | 1 TB transfer | <1 GB | $0 |
| OpenRouter | Free tier | ~1K LLM calls | $0 |
| **Total** | | | **$0** |
