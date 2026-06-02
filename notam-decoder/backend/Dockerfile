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
