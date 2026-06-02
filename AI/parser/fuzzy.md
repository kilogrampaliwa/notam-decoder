# Fuzzy NOTAM Parser

## Trigger
Called when deterministic parser fails to extract required fields.
Sets `parse_method = "fuzzy"`. Frontend shows amber warning banner.

## Strategy
Scan raw input character-by-character for recognizable patterns.
Delimiters may be any combination of: `/`, `\`, `|`, `{`, `}`, `;`, multiple spaces.
Do NOT rely on position or delimiter — rely on content shape.

## Pattern Recognition Rules

| Field | Regex pattern | Example match |
|---|---|---|
| Q-code | `Q[A-Z]{4}` | `QMRLC` |
| ICAO airport | `\b[A-Z]{4}\b` (4 uppercase letters) | `EPWA` |
| FIR code | `\b[A-Z]{4}\b` appearing before or near Q-code | `EPWW` |
| Date/time | `\d{10}` (exactly 10 digits) | `2401150600` |
| Coordinates | `\d{4}N\d{5}E` or `\d{4}S\d{5}W` | `5214N02058E` |
| Altitude FL | `FL\d{2,3}` | `FL100` |
| Altitude FT | `\d{3,5}FT` | `2500FT` |
| Runway | `RWY\s?\d{2}[LRC]?(/\d{2}[LRC]?)?` | `RWY 29L/11R` |
| Frequency | `1\d{2}\.\d{3}` | `120.925` |
| NOTAM type | `NOTAM[NRC]` | `NOTAMN` |

## Extraction Priority
1. Extract Q-code first — it determines template and severity.
2. Extract ICAO codes — first match is likely the aerodrome.
3. Extract dates — first 10-digit sequence is B), second is C).
4. Extract everything else from the remaining text.

## Confidence Scoring
After extraction, assign score per field:
- Q-code found: +40 points
- ICAO found: +20 points
- Both dates found: +20 points
- E-field text found (free text after last known field): +20 points

If total score < 60 → pass to LLM fallback with `fuzzy_gaps` list.
If score ≥ 60 → return result as `parse_method = "fuzzy"`.

## Output
Same schema as deterministic parser.
Unextracted fields → `null`, listed in `fuzzy_gaps: ["field_name", ...]`.
`fuzzy_gaps` is passed to LLM fallback to fill only those fields.
