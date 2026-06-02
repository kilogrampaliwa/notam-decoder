# Translation Pipeline

## Supported Languages
| Code | Language | Code | Language |
|---|---|---|---|
| `en` | English (default) | `nl` | Dutch |
| `pl` | Polish | `cs` | Czech |
| `de` | German | `sk` | Slovak |
| `fr` | French | `hu` | Hungarian |
| `es` | Spanish | `ro` | Romanian |
| `it` | Italian | `uk` | Ukrainian |
| `pt` | Portuguese | `ru` | Russian |
| | | `tr` | Turkish |

## When Translation Runs
- After template fill.
- Only if `language != "en"`.
- No LLM call for `language == "en"`.

## What Gets Translated
Only these three fields:
- `summary`
- `affected_area`
- `recommendation`

**Do NOT translate:**
- `valid_from`, `valid_to` (dates are universal)
- `abbreviations[].term` (technical terms stay in source language)
- Runway designators, ICAO codes, frequencies, FL values, numeric data

## LLM Call

### System prompt
```
Translate the following aviation information fields to {LANGUAGE_NAME}.
Preserve exactly: runway designators (e.g. RWY 29L), ICAO codes (e.g. EPWA), 
frequencies (e.g. 120.925 MHz), FL values, and all numeric data.
Return ONLY valid JSON with the same three keys — no explanation.
```

### User message
```json
{
  "summary": "...",
  "affected_area": "...",
  "recommendation": "..."
}
```

### Expected response
```json
{
  "summary": "...",
  "affected_area": "...",
  "recommendation": "..."
}
```

## LLM Parameters
| Parameter | Value |
|---|---|
| Temperature | 0.1 |
| Max output tokens | 300 |
| Timeout | 15s |
| Retries | 1 (on JSON parse failure) |

## Error Handling
On translation failure (timeout, parse error, LLM error):
1. Return the English original unchanged.
2. Add response header: `X-Translation-Failed: true`.
3. Log warning with `request_id` and language code.
4. Do NOT fail the entire request — English is always the fallback.

## Language Name Mapping (for system prompt)
```python
LANGUAGE_NAMES = {
    "pl": "Polish", "de": "German", "fr": "French", "es": "Spanish",
    "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "cs": "Czech",
    "sk": "Slovak", "hu": "Hungarian", "ro": "Romanian",
    "uk": "Ukrainian", "ru": "Russian", "tr": "Turkish",
}
```
