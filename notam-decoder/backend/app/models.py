from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, field_validator, model_validator

from app.messages import Msg
from app.security import SUPPORTED_LANGUAGES

_LANGUAGE_TYPE = Literal[
    "en", "pl", "de", "fr", "es", "it", "pt", "nl",
    "cs", "sk", "hu", "ro", "uk", "ru", "tr",
]


class NotamRequest(BaseModel):
    notam_text: str | None = None
    icao:       str | None = None
    language:   _LANGUAGE_TYPE = "en"

    @model_validator(mode="after")
    def exactly_one_source(self) -> NotamRequest:
        has_text = bool(self.notam_text and self.notam_text.strip())
        has_icao = bool(self.icao)
        if not has_text and not has_icao:
            raise ValueError(Msg.VALIDATION_EMPTY)
        if has_text and has_icao:
            raise ValueError(Msg.VALIDATION_BOTH)
        return self

    @field_validator("notam_text", mode="before")
    @classmethod
    def check_length(cls, v: str | None) -> str | None:
        if v is not None and len(v) > 10_000:
            raise ValueError(Msg.VALIDATION_TOO_LONG)
        return v

    @field_validator("language", mode="before")
    @classmethod
    def check_language(cls, v: str) -> str:
        if v not in SUPPORTED_LANGUAGES:
            raise ValueError(Msg.VALIDATION_LANGUAGE)
        return v


class AbbreviationItem(BaseModel):
    term:    str
    meaning: str


class TranslationResponse(BaseModel):
    summary:        str | None
    affected_area:  str | None
    valid_from:     str | None
    valid_to:       str | None
    abbreviations:  list[AbbreviationItem]
    severity:       Literal["low", "medium", "high"]
    recommendation: str | None
    share_id:       str
    original_notam: str
    cached:         bool
    parse_method:   Literal["exact", "fuzzy", "llm"]


class ErrorResponse(BaseModel):
    detail: str
