# Deterministic NOTAM Parser

## Trigger
Always attempted first. On success: `parse_method = "exact"`.
On failure (any required field missing): pass raw input to fuzzy parser.

## NOTAM Structure (ICAO standard)
```
[ID]/[YEAR] NOTAM[N|R|C]
Q) [FIR]/[QCODE]/[TRAFFIC]/[PURPOSE]/[SCOPE]/[LOWER]/[UPPER]/[COORD][RADIUS]
A) [ICAO]  B) [START_UTC]  C) [END_UTC | PERM]
D) [SCHEDULE]         (optional)
E) [FREE TEXT]
F) [LOWER LIMIT]  G) [UPPER LIMIT]   (optional)
```

## Field Extraction Rules

### Q-line
Split on `/`. Exactly 9 fields after `Q)`.
| Index | Field | Notes |
|---|---|---|
| 0 | FIR | 4-letter ICAO FIR code |
| 1 | Q-code | 5 chars, starts with `Q` → look up in `library/qcodes.md` |
| 2 | Traffic | `I`=IFR, `V`=VFR, `IV`=both |
| 3 | Purpose | `N`=immediate, `B`=pre-flight, `O`=FIR, `M`=misc |
| 4 | Scope | `A`=aerodrome, `E`=en-route, `W`=nav warning |
| 5 | Lower alt | 3-digit FL (e.g. `000`) |
| 6 | Upper alt | 3-digit FL (e.g. `999`) |
| 7 | Coordinates | `DDMMN DDDMME` |
| 8 | Radius | NM |

### Date Fields
Format: `YYMMDDHHMM` UTC → parse to ISO 8601.
`C) PERM` or missing C) → `valid_to = null`.

### E Field
Free text. Extract everything after `E)`, trim whitespace. May span multiple lines.
Used for: severity hints, runway designators, frequencies, reason text.

## Severity Mapping (Q-code → severity)
| Q-code chars 2–3 | Condition chars 4–5 | Severity |
|---|---|---|
| MR, MX, MT (movement area) | LC, CC, RC (closed) | high |
| IL, IA, IN (instrument approach) | any | high |
| NA, NN, VN (navaid) | XX, AS (unserviceable) | high |
| SA, SZ (airspace) | ZZ, XX (closed/restricted) | high |
| FA, FL, FT, FR (lighting) | XX (unserviceable) | medium |
| SC, SP (comms/procedure) | XX, CH (change) | medium |
| WH, WB, WO (wildlife/obstacle) | any | low |
| QA (administrative) | any | low |
| default | any | low |

Severity is also cross-checked against E field keywords:
- `CLSD`, `CLOSED`, `UNSERVICEABLE`, `U/S` → bump to at least `medium`
- `CAT II`, `CAT III`, `IFR` + negative context → `high`

## Output Schema
```python
{
  "summary": str | None,           # filled from response_library template
  "affected_area": str | None,     # from Q-line + E field
  "valid_from": str | None,        # ISO 8601
  "valid_to": str | None,          # ISO 8601 or null
  "abbreviations": list[dict],     # from library/abbreviations lookup on E field
  "severity": "low" | "medium" | "high",
  "recommendation": str | None,    # filled from response_library template
  "parse_method": "exact",
  "template_key": str,             # e.g. "runway_closed" — used by Jinja
  "_extracted": dict,              # raw values for template variables
}
```

## Required Fields
`severity`, `parse_method`, `valid_from`, `valid_to`.
`summary`, `affected_area`, `recommendation` may be `null` if template not found — LLM fills them.
