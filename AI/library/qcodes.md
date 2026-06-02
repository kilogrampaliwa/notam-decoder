# Q-Code Reference Library

## Purpose
Data file spec for `backend/library/qcodes.json`.
Parser uses this to map Q-codes → NOTAM type, severity, template key, and human-readable subject.

## File Format
```json
{
  "QMRLC": {
    "subject":      "Runway",
    "condition":    "Closed",
    "severity":     "high",
    "template_key": "runway_closed",
    "description":  "Runway closed"
  }
}
```

## Required Fields per Entry
| Field | Type | Description |
|---|---|---|
| `subject` | string | Human-readable subject (e.g. "Runway", "ILS", "VOR") |
| `condition` | string | Human-readable condition (e.g. "Closed", "Unserviceable", "Changed") |
| `severity` | `low\|medium\|high` | Default severity for this Q-code |
| `template_key` | string | Key into response_library (e.g. `runway_closed`, `ils_unserviceable`) |
| `description` | string | One-line plain English description |

## Q-Code Structure
```
Q [XX] [XX]
  ↑     ↑
  │     └─ Condition (2 letters): LC=closed, XX=unserviceable, CH=change, AS=out of service
  └─────── Subject  (2 letters): MR=runway, IL=ILS, NA=navaid, SA=airspace, FA=lighting, SC=comms
```

## Mandatory Entries (minimum viable library)

### Runway / Movement Area (QM_)
| Q-code | Description | Severity | Template |
|---|---|---|---|
| QMRLC | Runway closed | high | runway_closed |
| QMRXX | Runway unserviceable | high | runway_closed |
| QMXLC | Taxiway closed | high | runway_closed |
| QMTLC | Stopway/clearway closed | high | runway_closed |
| QMRCH | Runway change | medium | generic |

### ILS / Instrument (QI_)
| Q-code | Description | Severity | Template |
|---|---|---|---|
| QILXX | ILS unserviceable | high | ils_unserviceable |
| QICAS | ILS CAT II/III unserviceable | high | ils_unserviceable |
| QILAS | ILS unserviceable | high | ils_unserviceable |
| QINAS | RNAV/GNSS approach unserviceable | high | ils_unserviceable |

### Navaid (QN_)
| Q-code | Description | Severity | Template |
|---|---|---|---|
| QNMAS | NDB unserviceable | high | navaid_outage |
| QNDAS | DME unserviceable | high | navaid_outage |
| QNVAS | VOR unserviceable | high | navaid_outage |
| QNVCH | VOR frequency change | medium | navaid_change |

### Airspace (QS_)
| Q-code | Description | Severity | Template |
|---|---|---|---|
| QSAZZ | Airspace closed | high | airspace_restriction |
| QSAXX | Airspace restricted | high | airspace_restriction |
| QSASP | Airspace suspended | high | airspace_restriction |

### Lighting (QF_)
| Q-code | Description | Severity | Template |
|---|---|---|---|
| QFAXX | Aerodrome lighting unserviceable | medium | lighting_outage |
| QFLXX | Runway lighting unserviceable | medium | lighting_outage |
| QFTXX | Threshold lighting unserviceable | medium | lighting_outage |

### Communication (QS_ comms, QC_)
| Q-code | Description | Severity | Template |
|---|---|---|---|
| QSCXX | ATC frequency change | medium | freq_change |
| QSPXX | Procedure change | medium | generic |

### Wildlife / Obstacle (QW_, QO_)
| Q-code | Description | Severity | Template |
|---|---|---|---|
| QFAHX | Bird activity | low | bird_activity |
| QWHLW | Wildlife hazard | low | bird_activity |
| QOBXX | Obstacle | low | obstacle |
| QOWXX | Obstacle warning | low | obstacle |

## Fallback
Q-codes not in the library → `template_key = "generic"`, `severity = "low"`.
Parser logs the unknown Q-code for future library additions.
