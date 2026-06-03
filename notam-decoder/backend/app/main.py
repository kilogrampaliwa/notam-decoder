from __future__ import annotations

import logging
import os
import time
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.cache import cache_get, cache_set
from app.llm_fallback import fill_gaps
from app.translator import translate_fields
from app.messages import Msg
from app.models import ErrorResponse, NotamRequest, TranslationResponse
from app.parser import deterministic, fuzzy
from app.security import (
    check_general_rate_limit,
    check_llm_rate_limit,
    sanitize_input,
    validate_icao,
)
from app.services.notam_fetcher import fetch_notams
from app.templates.filler import fill_response
from app.utils import (
    RequestIdFilter,
    RequestIdMiddleware,
    make_share_id,
    setup_logging,
)

setup_logging()
logger = logging.getLogger(__name__)
for handler in logging.root.handlers:
    handler.addFilter(RequestIdFilter())

# ── App setup ─────────────────────────────────────────────────────────────────

app = FastAPI(title="NOTAM Decoder API", version="0.2.0")

app.add_middleware(RequestIdMiddleware)


@app.get("/")
@app.get("/health")
async def health():
    return {"status": "ok"}


_allowed_origins = [
    o.strip()
    for o in os.environ.get("ALLOWED_ORIGIN", "http://localhost:5173").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["X-Translation-Failed", "X-Request-Id"],
)

try:
    from mangum import Mangum
    handler = Mangum(app)
except ImportError:
    pass


# ── Internal helpers ──────────────────────────────────────────────────────────

def _needs_llm(parsed: dict) -> bool:
    """True when the result has gaps that must be filled by the LLM."""
    if parsed.get("parse_method") == "llm":
        return True
    gaps = parsed.get("fuzzy_gaps", [])
    return bool(gaps) or parsed.get("summary") is None


def _build_response_payload(
    parsed: dict,
    notam_text: str,
    share_id: str,
    cached: bool,
) -> dict:
    """Assemble the dict that maps directly to TranslationResponse."""
    return {
        "summary":        parsed.get("summary"),
        "affected_area":  parsed.get("affected_area"),
        "valid_from":     parsed.get("valid_from"),
        "valid_to":       parsed.get("valid_to"),
        "abbreviations":  parsed.get("abbreviations", []),
        "severity":       parsed.get("severity", "low"),
        "recommendation": parsed.get("recommendation"),
        "share_id":       share_id,
        "original_notam": notam_text,
        "cached":         cached,
        "parse_method":   parsed.get("parse_method", "llm"),
    }


# ── Routes ────────────────────────────────────────────────────────────────────

@app.post(
    "/translate",
    response_model=TranslationResponse,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        408: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
async def translate(req: NotamRequest, request: Request, response: Response) -> TranslationResponse:
    t_start = time.monotonic()

    # 1. General rate limit
    check_general_rate_limit(request)

    # 2. Resolve notam_text
    sample_data = False
    if req.icao:
        icao = req.icao.upper()
        validate_icao(icao)
        logger.info("Fetching NOTAMs for ICAO=%s", icao)
        notams = await fetch_notams(icao)
        if not notams:
            raise HTTPException(
                status_code=404,
                detail=Msg.NOT_FOUND_ICAO.format(icao=icao),
            )
        notam_text = notams[0]
        sample_data = getattr(notams, "_sample", False)
    else:
        notam_text = sanitize_input(req.notam_text or "")

    # 3. share_id + cache lookup
    share_id = make_share_id(notam_text, req.language)
    cached_data = await cache_get(share_id)
    if cached_data:
        logger.info(
            "share_id=%s parse_method=%s language=%s cached=true status=200 dur=%.3fs",
            share_id, cached_data.get("parse_method"), req.language,
            time.monotonic() - t_start,
        )
        return TranslationResponse(**cached_data, cached=True)

    # 4. Parser pipeline
    parsed = deterministic.parse(notam_text)
    if parsed is None:
        logger.debug("Deterministic failed — trying fuzzy")
        parsed = fuzzy.parse(notam_text)

    # 5. Template fill (pre-written EN response library)
    parsed = fill_response(parsed)

    # 6. LLM fallback — fills null fields when deterministic/fuzzy parsing left gaps
    if _needs_llm(parsed):
        check_llm_rate_limit(request)
        parsed = await fill_gaps(parsed, notam_text, req.language)

    # 7. Translation — only when language != "en"; non-fatal on failure
    translation_failed = False
    if req.language != "en":
        parsed, translation_failed = await translate_fields(parsed, req.language)
        if translation_failed:
            logger.warning(
                "Translation failed share_id=%s lang=%s", share_id, req.language
            )
            response.headers["X-Translation-Failed"] = "true"

    # 9. Warn if sample data was used (ICAO path, source timed out)
    if sample_data:
        logger.warning("sample_data share_id=%s", share_id)

    # 10. Build + cache response — skip cache when translation failed to avoid caching English fallback
    payload = _build_response_payload(parsed, notam_text, share_id, cached=False)
    if not translation_failed:
        cache_payload = {k: v for k, v in payload.items() if k != "cached"}
        await cache_set(share_id, cache_payload)

    logger.info(
        "share_id=%s parse_method=%s language=%s cached=false status=200 dur=%.3fs",
        share_id, payload["parse_method"], req.language,
        time.monotonic() - t_start,
    )
    return TranslationResponse(**payload)


@app.get(
    "/notam/{share_id}",
    response_model=TranslationResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_notam(share_id: str) -> TranslationResponse:
    cached_data = await cache_get(share_id)
    if not cached_data:
        raise HTTPException(status_code=404, detail=Msg.NOT_FOUND_SHARE)
    return TranslationResponse(**cached_data, cached=True)
