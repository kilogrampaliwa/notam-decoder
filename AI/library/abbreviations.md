# NOTAM Abbreviation Dictionary

## Purpose
Data file spec for `backend/library/abbreviations.json`.
Used by the parser to annotate `abbreviations[]` in the response — no LLM needed for known terms.

## File Format
```json
{
  "ACFT": "Aircraft",
  "AGL":  "Above Ground Level",
  "AMSL": "Above Mean Sea Level"
}
```
Keys: uppercase abbreviation. Values: full English meaning.

## Lookup Logic
1. Tokenize `original_notam` by whitespace and punctuation.
2. For each token, check against dictionary (uppercase match).
3. Build `abbreviations[]` list from matches, deduplicated.
4. Longer matches take priority over shorter (e.g. `ILS` before `I`).

## Mandatory Entries (minimum viable dictionary)

### General Aviation
| Abbreviation | Meaning |
|---|---|
| ACFT | Aircraft |
| AGL | Above Ground Level |
| AMSL | Above Mean Sea Level |
| ATC | Air Traffic Control |
| ATIS | Automatic Terminal Information Service |
| CAT | Category |
| CLSD | Closed |
| DUE TO | (phrase — skip) |
| FIR | Flight Information Region |
| FL | Flight Level |
| FT | Feet |
| GND | Ground |
| HR | Hours |
| HGT | Height |
| ICAO | International Civil Aviation Organisation |
| IFR | Instrument Flight Rules |
| LGT | Light / Lighting |
| MAINT | Maintenance |
| MHZ | Megahertz |
| MIN | Minutes |
| NOTAM | Notice to Airmen |
| NM | Nautical Miles |
| OPS | Operations |
| PERM | Permanent |
| RWY | Runway |
| TFC | Traffic |
| TIL | Until |
| TMP | Temporary |
| TWY | Taxiway |
| UTC | Coordinated Universal Time |
| VFR | Visual Flight Rules |
| VMC | Visual Meteorological Conditions |
| WEF | With Effect From |

### Instrument Procedures & Navaids
| Abbreviation | Meaning |
|---|---|
| CAT I | Category I ILS (DH 200ft, RVR 550m) |
| CAT II | Category II ILS (DH 100ft, RVR 300m) |
| CAT III | Category III ILS (DH <100ft or no DH) |
| DME | Distance Measuring Equipment |
| GP | Glidepath |
| GNSS | Global Navigation Satellite System |
| ILS | Instrument Landing System |
| IMC | Instrument Meteorological Conditions |
| LLZ | Localizer |
| LOC | Localizer |
| NDB | Non-Directional Beacon |
| OCA | Obstacle Clearance Altitude |
| OCH | Obstacle Clearance Height |
| RNAV | Area Navigation |
| RNP | Required Navigation Performance |
| VOR | VHF Omnidirectional Range |

### Aerodrome
| Abbreviation | Meaning |
|---|---|
| APCH | Approach |
| APRON | Aircraft parking and servicing area |
| ARR | Arrival |
| ATTN | Attention |
| DEP | Departure |
| DTHR | Displaced Threshold |
| ELEV | Elevation |
| LDA | Landing Distance Available |
| MEHT | Minimum Eye Height over Threshold |
| PAPI | Precision Approach Path Indicator |
| PCN | Pavement Classification Number |
| RESA | Runway End Safety Area |
| STOPWAY | Area beyond runway end |
| TORA | Take-Off Run Available |
| TODA | Take-Off Distance Available |
| VASI | Visual Approach Slope Indicator |

### Airspace
| Abbreviation | Meaning |
|---|---|
| ADIZ | Air Defence Identification Zone |
| ATZ | Aerodrome Traffic Zone |
| CTR | Control Zone |
| CTA | Control Area |
| FUA | Flexible Use of Airspace |
| MATZ | Military Aerodrome Traffic Zone |
| MCTR | Military Control Zone |
| MOA | Military Operations Area |
| TMA | Terminal Manoeuvring Area |
| TRA | Temporary Reserved Area |
| TSA | Temporary Segregated Area |
| UIR | Upper Information Region |

## Extension
Unknown abbreviations found in E field that are not in this dictionary → passed to LLM with:
```
Expand these aviation abbreviations: {unknown_terms}
Return JSON: {"TERM": "meaning", ...}
```
Merge LLM-returned meanings into `abbreviations[]` for the response.
