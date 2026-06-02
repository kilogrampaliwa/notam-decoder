# HTTP Error Codes & Messages

## Source of Truth
Both files must define the same keys and stay in sync:
- Backend: `backend/app/messages.py`
- Frontend: `frontend/src/messages.js`

Never hardcode error strings in route handlers or components — always reference these constants.

---

## 4xx — Client Errors

| Code | Key | User-facing message |
|---|---|---|
| 400 | `BAD_REQUEST` | "Invalid request. Please check your input and try again." |
| 404 | `NOT_FOUND_SHARE` | "Translation not found or has expired. Share links are valid for 24 hours." |
| 404 | `NOT_FOUND_ICAO` | "No active NOTAMs found for {icao}. The airport may have no current notices." |
| 408 | `TIMEOUT_SOURCE` | "Could not reach the NOTAM source in time. Showing sample data instead." |
| 422 | `VALIDATION_EMPTY` | "Please paste a NOTAM or enter an ICAO code." |
| 422 | `VALIDATION_BOTH` | "Provide either a NOTAM text or an ICAO code — not both." |
| 422 | `VALIDATION_TOO_LONG` | "Input is too long. Maximum 10,000 characters allowed." |
| 422 | `VALIDATION_ICAO_FORMAT` | "Invalid ICAO code. Must be 4 uppercase letters (e.g. EPWA, EGLL, KLAX)." |
| 422 | `VALIDATION_LANGUAGE` | "Unsupported language code." |
| 429 | `RATE_LIMIT_USER` | "Too many requests. Please wait a moment before trying again." |
| 429 | `RATE_LIMIT_AI` | "AI service rate limit reached. Please wait a moment and try again." |

## 5xx — Server Errors

| Code | Key | User-facing message |
|---|---|---|
| 502 | `AI_ERROR` | "AI service returned an unexpected response. Please try again." |
| 502 | `AI_HALLUCINATION` | "AI response could not be verified against the source NOTAM. Please try again." |
| 503 | `SERVICE_UNAVAILABLE` | "Service is temporarily unavailable. Please try again shortly." |
| 504 | `AI_TIMEOUT` | "AI service took too long to respond. Please try again." |

---

## Backend: messages.py
```python
class Msg:
    BAD_REQUEST           = "Invalid request. Please check your input and try again."
    NOT_FOUND_SHARE       = "Translation not found or has expired. Share links are valid for 24 hours."
    NOT_FOUND_ICAO        = "No active NOTAMs found for {icao}. The airport may have no current notices."
    TIMEOUT_SOURCE        = "Could not reach the NOTAM source in time. Showing sample data instead."
    VALIDATION_EMPTY      = "Please paste a NOTAM or enter an ICAO code."
    VALIDATION_BOTH       = "Provide either a NOTAM text or an ICAO code — not both."
    VALIDATION_TOO_LONG   = "Input is too long. Maximum 10,000 characters allowed."
    VALIDATION_ICAO_FORMAT = "Invalid ICAO code. Must be 4 uppercase letters (e.g. EPWA, EGLL, KLAX)."
    VALIDATION_LANGUAGE   = "Unsupported language code."
    RATE_LIMIT_USER       = "Too many requests. Please wait a moment before trying again."
    RATE_LIMIT_AI         = "AI service rate limit reached. Please wait a moment and try again."
    AI_ERROR              = "AI service returned an unexpected response. Please try again."
    AI_HALLUCINATION      = "AI response could not be verified against the source NOTAM. Please try again."
    SERVICE_UNAVAILABLE   = "Service is temporarily unavailable. Please try again shortly."
    AI_TIMEOUT            = "AI service took too long to respond. Please try again."
```

## Frontend: messages.js
```js
export const MSG = {
  BAD_REQUEST:            "Invalid request. Please check your input and try again.",
  NOT_FOUND_SHARE:        "Translation not found or has expired. Share links are valid for 24 hours.",
  NOT_FOUND_ICAO:         (icao) => `No active NOTAMs found for ${icao}. The airport may have no current notices.`,
  TIMEOUT_SOURCE:         "Could not reach the NOTAM source in time. Showing sample data instead.",
  VALIDATION_EMPTY:       "Please paste a NOTAM or enter an ICAO code.",
  VALIDATION_BOTH:        "Provide either a NOTAM text or an ICAO code — not both.",
  VALIDATION_TOO_LONG:    "Input is too long. Maximum 10,000 characters allowed.",
  VALIDATION_ICAO_FORMAT: "Invalid ICAO code. Must be 4 uppercase letters (e.g. EPWA, EGLL, KLAX).",
  VALIDATION_LANGUAGE:    "Unsupported language code.",
  RATE_LIMIT_USER:        "Too many requests. Please wait a moment before trying again.",
  RATE_LIMIT_AI:          "AI service rate limit reached. Please wait a moment and try again.",
  AI_ERROR:               "AI service returned an unexpected response. Please try again.",
  AI_HALLUCINATION:       "AI response could not be verified against the source NOTAM. Please try again.",
  SERVICE_UNAVAILABLE:    "Service is temporarily unavailable. Please try again shortly.",
  AI_TIMEOUT:             "AI service took too long to respond. Please try again.",
}
```
