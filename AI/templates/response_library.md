# Pre-Written Response Library

## Purpose
English sentence templates for each NOTAM type. The parser fills in values — LLM is NOT used
for EN summaries of recognized types. Templates use Jinja2 variable syntax.

## Runway / Taxiway

### Closed (QMRLC, QMXLC, QMTLC)
```
summary:        "{{ runway }} is closed{{ ' due to ' + reason if reason else '' }}."
affected_area:  "{{ runway }}"
recommendation: "Use {{ alternate_runway }} for operations."
              | "Expect single-runway operations. Confirm with ATC." (if no alternate)
```

### Partially restricted
```
summary:        "{{ runway }} is partially restricted. {{ restriction_detail }}."
affected_area:  "{{ runway }}"
recommendation: "Reduced capacity. Confirm usable lengths with ATC."
```

## ILS / Instrument Approach

### ILS unserviceable (QILXX)
```
summary:        "ILS for {{ runway }} is unserviceable. {{ cat }} operations only."
affected_area:  "ILS {{ runway }}"
recommendation: "File alternate instrument approach. OCA/H {{ ocha if ocha else 'see plates' }}."
```

### ILS partially serviceable (localizer or glidepath only)
```
summary:        "ILS {{ component }} for {{ runway }} unserviceable. {{ serviceable }} serviceable."
affected_area:  "ILS {{ runway }} — {{ component }}"
recommendation: "Non-precision approach only. Check approach plates."
```

### RNAV / GNSS procedure (QINAS, QINXX)
```
summary:        "RNAV/GNSS approach for {{ runway }} is {{ status }}."
affected_area:  "RNAV {{ runway }}"
recommendation: "Use alternate approach procedure. Check NOTAMs for backup."
```

## Navaid

### Outage (QNMAS, QNDAS, QNVXX)
```
summary:        "{{ navaid_name }} {{ navaid_type }} is unserviceable."
affected_area:  "{{ navaid_name }} ({{ navaid_type }})"
recommendation: "Use alternate navigation source. Check procedure for backup."
```

### Frequency change / shift
```
summary:        "{{ navaid_name }} frequency changed to {{ new_freq }} {{ unit }}."
affected_area:  "{{ navaid_name }}"
recommendation: "Update navigation database and radio presets."
```

## Airspace

### Restriction / Closure (QSAZZ, QSAXX)
```
summary:        "Airspace {{ airspace_id }} restricted{{ ' FL' + lower + '–FL' + upper if lower else '' }}{{ ' from ' + valid_from_short if valid_from_short else '' }}."
affected_area:  "{{ airspace_id }}{{ ' FL' + lower + '–FL' + upper if lower else '' }}"
recommendation: "Obtain clearance before entering or file alternate route."
```

## Lighting

### Approach / runway lighting outage (QFAXX, QFLXX)
```
summary:        "{{ light_type }} at {{ location }} is unserviceable."
affected_area:  "{{ light_type }} — {{ location }}"
recommendation: "Night or low-visibility operations may not be available. Verify with ATC."
```

## Communication / Frequency

### Frequency change (QSCXX)
```
summary:        "{{ facility }} frequency changed from {{ old_freq }} MHz to {{ new_freq }} MHz."
affected_area:  "{{ facility }}"
recommendation: "Update aircraft documentation and radio presets."
```

### Frequency unserviceable
```
summary:        "{{ facility }} on {{ freq }} MHz is unserviceable."
affected_area:  "{{ facility }} {{ freq }} MHz"
recommendation: "Use backup frequency. Confirm with ATC before flight."
```

## Obstacle / Wildlife

### Bird activity (QFAHX)
```
summary:        "Bird activity reported in the vicinity of {{ aerodrome }}. Strike risk elevated."
affected_area:  "{{ aerodrome }} vicinity"
recommendation: "Caution on final approach and initial climb."
```

### Obstacle / crane (QOBXX, QOWXX)
```
summary:        "{{ obstacle_type }} {{ obstacle_height }} located within {{ radius }}NM of {{ location }}."
affected_area:  "{{ location }} ±{{ radius }}NM"
recommendation: "Maintain obstacle clearance. Verify safe altitude on departure/arrival plates."
```

## Generic (unknown Q-code or no template match)
```
summary:        null  → LLM generates
affected_area:  null  → LLM generates
recommendation: null  → LLM generates
```

## Template Variable Sources
| Variable | Extracted from |
|---|---|
| `runway` | Q-line scope + E field regex (`RWY \d{2}[LRC]?`) |
| `reason` | E field — text after `DUE TO` |
| `alternate_runway` | E field — runway designators not matching primary |
| `cat` | E field — `CAT [I\|II\|III]` |
| `ocha` | E field — `OCA/H \d+FT` |
| `navaid_name` | E field + library lookup by Q-code |
| `navaid_type` | Q-code chars 3–4 (VOR, NDB, DME, ILS) |
| `old_freq` / `new_freq` | E field regex (`1\d{2}\.\d{3}`) |
| `light_type` | Q-code + library |
| `airspace_id` | E field |
| `lower` / `upper` | Q-line fields 5–6 |
| `obstacle_type` | E field |
| `obstacle_height` | F) field or E field regex |
| `radius` | Q-line field 8 |
