from __future__ import annotations

import re
from datetime import datetime, timezone
from html import escape as html_escape
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from jinja2 import Template as _TextTemplate  # plain text rendering, no autoescape

# ── Jinja2 environment for HTML card templates ────────────────────────────────

_TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"

html_env = Environment(
    loader=FileSystemLoader(_TEMPLATES_DIR),
    autoescape=select_autoescape(["html"]),
)

# ── Q-code chars 2–3 → HTML template filename ────────────────────────────────

_QCODE_TO_TEMPLATE: dict[str, str] = {
    "MR": "runway.html", "MX": "runway.html", "MT": "runway.html",
    "IL": "ils.html",    "IA": "ils.html",    "IN": "ils.html",
    "NA": "navaid.html", "NN": "navaid.html", "NV": "navaid.html",
    "ND": "navaid.html",
    "SA": "airspace.html", "SZ": "airspace.html", "SU": "airspace.html",
    "FA": "lighting.html", "FL": "lighting.html", "FT": "lighting.html",
    "FR": "lighting.html",
    "SC": "comms.html",  "SP": "comms.html",
    "WH": "obstacle.html", "WB": "obstacle.html", "WO": "obstacle.html",
    "OB": "obstacle.html", "OW": "obstacle.html",
    "QA": "generic.html",
}


def html_template_for(qcode: str) -> str:
    """Return the HTML template filename for a given Q-code."""
    chars = qcode[1:3] if len(qcode) == 5 else ""
    return _QCODE_TO_TEMPLATE.get(chars, "generic.html")


# ── Response library: Jinja2 text templates ──────────────────────────────────

_RESPONSE_LIBRARY: dict[str, dict[str, str | None]] = {
    "runway_closed": {
        "summary":        "{{ runway or 'Runway' }} is closed{{ ' due to ' + reason if reason else '' }}.",
        "affected_area":  "{{ runway or location or 'Aerodrome' }}",
        "recommendation": "{% if alternate_runway %}Use {{ alternate_runway }} for operations.{% else %}Expect single-runway operations. Confirm with ATC.{% endif %}",
    },
    "ils_unserviceable": {
        "summary":        "ILS{% if runway %} for {{ runway }}{% endif %} is unserviceable.{% if cat %} {{ cat }} operations only.{% endif %}",
        "affected_area":  "ILS{% if runway %} {{ runway }}{% endif %}",
        "recommendation": "File alternate instrument approach. OCA/H {{ ocha if ocha else 'see plates' }}.",
    },
    "navaid_outage": {
        "summary":        "{{ navaid_name }} {{ navaid_type }} is unserviceable.",
        "affected_area":  "{{ navaid_name }}{% if navaid_type %} ({{ navaid_type }}){% endif %}",
        "recommendation": "Use alternate navigation source. Check procedure for backup.",
    },
    "navaid_change": {
        "summary":        "{{ navaid_name }} frequency changed to {{ new_freq }}{% if unit %} {{ unit }}{% endif %}.",
        "affected_area":  "{{ navaid_name }}",
        "recommendation": "Update navigation database and radio presets.",
    },
    "airspace_restriction": {
        "summary":        "Airspace {{ airspace_id }} restricted{% if lower and lower != '0' %} FL{{ lower }}–FL{{ upper }}{% endif %}{% if valid_from_short %} from {{ valid_from_short }}{% endif %}.",
        "affected_area":  "{{ airspace_id }}{% if lower and lower != '0' %} FL{{ lower }}–FL{{ upper }}{% endif %}",
        "recommendation": "Obtain clearance before entering or file alternate route.",
    },
    "lighting_outage": {
        "summary":        "{{ light_type }} at {{ location }} is unserviceable.",
        "affected_area":  "{{ light_type }} — {{ location }}",
        "recommendation": "Night or low-visibility operations may not be available. Verify with ATC.",
    },
    "freq_change": {
        "summary":        "{{ facility }} frequency changed{% if old_freq %} from {{ old_freq }} MHz{% endif %} to {{ new_freq }} MHz.",
        "affected_area":  "{{ facility }}",
        "recommendation": "Update aircraft documentation and radio presets.",
    },
    "bird_activity": {
        "summary":        "Bird activity reported in the vicinity of {{ aerodrome }}. Strike risk elevated.",
        "affected_area":  "{{ aerodrome }} vicinity",
        "recommendation": "Caution on final approach and initial climb.",
    },
    "obstacle": {
        "summary":        "{{ obstacle_type }}{% if obstacle_height %} {{ obstacle_height }}{% endif %} located within {{ radius }}NM of {{ location }}.",
        "affected_area":  "{{ location }} ±{{ radius }}NM",
        "recommendation": "Maintain obstacle clearance. Verify safe altitude on departure/arrival plates.",
    },
    "generic": {
        "summary":        None,   # LLM fills
        "affected_area":  None,
        "recommendation": None,
    },
}

# ── Template variable extraction ──────────────────────────────────────────────

_RE_RUNWAY     = re.compile(r'RWY\s+(\d{2}[LRC]?(?:/\d{2}[LRC]?)?)', re.IGNORECASE)
_RE_DUE_TO     = re.compile(r'DUE\s+TO\s+(.+?)(?:\.|$)', re.IGNORECASE | re.MULTILINE)
_RE_CAT        = re.compile(r'\bCAT\s+(III|II|I)\b', re.IGNORECASE)
_RE_FREQ       = re.compile(r'(1\d{2}\.\d{3})')
_RE_OCHA       = re.compile(r'OCA/H\s+(\d+\s*FT)', re.IGNORECASE)
_RE_HEIGHT     = re.compile(r'(\d+\s*(?:FT|M)\s+(?:AGL|AMSL))', re.IGNORECASE)
_RE_NAVAID_ID  = re.compile(r'\b([A-Z]{2,5})\s+(?:VOR|NDB|DME|ILS|RNAV)\b')
_RE_OBSTACLE   = re.compile(r'\b(CRANE|TOWER|MAST|ANTENNA|WIND\s+TURBINE|OBSTACLE)\b', re.IGNORECASE)

_NAVAID_TYPE_MAP = {
    "NM": "NDB", "ND": "DME", "NV": "VOR",
    "IL": "ILS", "IA": "ILS", "IN": "RNAV/GNSS",
}

_LIGHT_TYPE_MAP = {
    "FA": "Aerodrome lighting",  "FL": "Runway lighting",
    "FT": "Threshold lighting",  "FR": "Approach lighting",
}


def _extract_template_vars(extracted: dict) -> dict[str, Any]:
    e = extracted.get("e_text", "")
    qcode = extracted.get("qcode", "")
    qmid = qcode[1:3] if len(qcode) == 5 else ""
    icao = extracted.get("icao") or ""
    fir  = extracted.get("fir") or ""
    location = icao or fir

    # Runway
    rwy_m = _RE_RUNWAY.search(e)
    runway = ("RWY " + rwy_m.group(1)) if rwy_m else None
    alternate_runway = None
    if rwy_m and "/" in rwy_m.group(1):
        parts = rwy_m.group(1).split("/", 1)
        alternate_runway = "RWY " + parts[1]

    # Reason
    due_m = _RE_DUE_TO.search(e)
    reason = due_m.group(1).strip().lower() if due_m else None

    # ILS category
    cat_m = _RE_CAT.search(e)
    cat = ("CAT " + cat_m.group(1).upper()) if cat_m else None

    # OCA/H
    ocha_m = _RE_OCHA.search(e)
    ocha = ocha_m.group(1) if ocha_m else None

    # Frequencies (VHF range 118–137 MHz)
    freqs = _RE_FREQ.findall(e)
    old_freq = freqs[0] if len(freqs) >= 2 else None
    new_freq = freqs[-1] if freqs else None

    # Navaid
    navaid_type = _NAVAID_TYPE_MAP.get(qmid, "")
    nav_m = _RE_NAVAID_ID.search(e)
    navaid_name = nav_m.group(1) if nav_m else location

    # Altitude limits — strip leading zeros, keep at least "0"
    lower = (extracted.get("lower_alt") or "000").lstrip("0") or "0"
    upper = (extracted.get("upper_alt") or "999").lstrip("0") or "999"
    radius = extracted.get("radius") or "0"

    # Lighting
    light_type = _LIGHT_TYPE_MAP.get(qmid, "Lighting")

    # Obstacle
    obs_m = _RE_OBSTACLE.search(e)
    obstacle_type = obs_m.group(0).title() if obs_m else "Obstacle"
    height_m = _RE_HEIGHT.search(e) or _RE_HEIGHT.search(extracted.get("lower_limit") or "")
    obstacle_height = height_m.group(0) if height_m else None

    return {
        "runway":           runway,
        "alternate_runway": alternate_runway,
        "reason":           reason,
        "cat":              cat,
        "ocha":             ocha,
        "old_freq":         old_freq,
        "new_freq":         new_freq,
        "unit":             "MHz",
        "navaid_type":      navaid_type,
        "navaid_name":      navaid_name,
        "airspace_id":      location or "airspace",
        "light_type":       light_type,
        "location":         location,
        "facility":         location,
        "aerodrome":        icao or location,
        "lower":            lower,
        "upper":            upper,
        "radius":           radius,
        "obstacle_type":    obstacle_type,
        "obstacle_height":  obstacle_height,
        "valid_from_short": None,   # caller fills if needed
    }


def _render_text(template_str: str | None, tvars: dict) -> str | None:
    if not template_str:
        return None
    try:
        return _TextTemplate(template_str).render(**tvars).strip() or None
    except Exception:
        return None


# ── Public API ─────────────────────────────────────────────────────────────────

def fill_response(parsed: dict) -> dict:
    """Fill summary, affected_area, recommendation from the pre-written response library.

    Mutates and returns parsed. Fields remain None for the generic template_key
    (LLM fallback fills those later).
    """
    template_key = parsed.get("template_key", "generic")
    lib = _RESPONSE_LIBRARY.get(template_key, _RESPONSE_LIBRARY["generic"])

    if lib["summary"] is None:
        return parsed  # generic — nothing to fill yet

    tvars = _extract_template_vars(parsed.get("_extracted", {}))

    parsed["summary"]        = _render_text(lib["summary"], tvars)
    parsed["affected_area"]  = _render_text(lib["affected_area"], tvars)
    parsed["recommendation"] = _render_text(lib["recommendation"], tvars)

    return parsed


def format_date(iso_str: str | None) -> str | None:
    """Format an ISO 8601 UTC string to '15 Jan 2024 06:00 UTC'."""
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str)
        return f"{dt.day} {dt.strftime('%b %Y %H:%M')} UTC"
    except ValueError:
        return iso_str


def inject_tooltips(text: str, abbreviations: list[dict]) -> str:
    """HTML-escape text then wrap known abbreviation terms in <abbr> tooltip tags.

    Processes longest terms first to prevent 'CAT' from matching inside 'CAT III'.
    Uses placeholders so earlier substitutions aren't affected by later ones.
    Returns a safe HTML string (suitable for |safe in Jinja2 templates).
    """
    text = html_escape(text)
    sorted_abbrevs = sorted(abbreviations, key=lambda a: len(a["term"]), reverse=True)
    replacements: list[tuple[str, str]] = []
    counter = [0]

    for abbrev in sorted_abbrevs:
        term = abbrev["term"]
        safe_title = (
            abbrev["meaning"]
            .replace("&", "&amp;")
            .replace('"', "&quot;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

        def _make_replacement(m: re.Match, title: str = safe_title) -> str:
            idx = counter[0]
            counter[0] += 1
            placeholder = f"\x00ABBR{idx}\x00"
            replacements.append(
                (placeholder, f'<abbr class="notam-term" title="{title}">{m.group(0)}</abbr>')
            )
            return placeholder

        pattern = r"(?<![A-Z0-9])" + re.escape(term) + r"(?![A-Z0-9])"
        text = re.sub(pattern, _make_replacement, text, flags=re.IGNORECASE)

    for placeholder, html in replacements:
        text = text.replace(placeholder, html)

    return text
