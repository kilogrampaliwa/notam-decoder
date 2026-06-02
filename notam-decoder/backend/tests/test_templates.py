"""
Tests for app/templates/filler.py.
Covers html_template_for, fill_response, _render_text, format_date, inject_tooltips.
"""
import pytest

from app.templates.filler import (
    fill_response,
    format_date,
    html_template_for,
    inject_tooltips,
)


# ---------------------------------------------------------------------------
# html_template_for
# ---------------------------------------------------------------------------

def test_html_template_runway():
    assert html_template_for("QMRLC") == "runway.html"


def test_html_template_ils():
    assert html_template_for("QILXX") == "ils.html"


def test_html_template_generic_for_unknown():
    assert html_template_for("QZZZZ") == "generic.html"


def test_html_template_short_qcode_returns_generic():
    assert html_template_for("QMRL") == "generic.html"


def test_html_template_comms():
    assert html_template_for("QSCXX") == "comms.html"


# ---------------------------------------------------------------------------
# fill_response
# ---------------------------------------------------------------------------

def _make_parsed(template_key: str, e_text: str = "", icao: str = "EPWA") -> dict:
    return {
        "summary": None,
        "affected_area": None,
        "recommendation": None,
        "severity": "low",
        "parse_method": "exact",
        "template_key": template_key,
        "_extracted": {
            "fir": "EPWW",
            "qcode": f"Q{template_key[:4].upper()}" if template_key != "generic" else "QZZZZ",
            "icao": icao,
            "e_text": e_text,
            "lower_alt": "000",
            "upper_alt": "999",
            "radius": "005",
            "coords": "5213N02100E",
            "schedule": None,
            "lower_limit": None,
            "upper_limit": None,
        },
    }


def test_fill_response_generic_returns_unchanged():
    """Generic template_key → no fill (LLM handles it later), returns as-is."""
    parsed = _make_parsed("generic")
    result = fill_response(parsed)
    assert result["summary"] is None
    assert result["affected_area"] is None
    assert result["recommendation"] is None


def test_fill_response_runway_closed_fills_summary():
    parsed = _make_parsed("runway_closed", e_text="RWY 29L/11R CLSD FOR MAINTENANCE.")
    result = fill_response(parsed)
    assert result["summary"] is not None
    assert "29L" in result["summary"] or "closed" in result["summary"].lower()


def test_fill_response_bird_activity_fills_recommendation():
    parsed = _make_parsed("bird_activity", e_text="BIRD ACTIVITY IN VCY OF AERODROME.", icao="EPWA")
    result = fill_response(parsed)
    assert result["recommendation"] is not None


def test_fill_response_freq_change_fills_fields():
    parsed = _make_parsed("freq_change", e_text="TWR FREQ CHANGED FROM 119.025 TO 120.750 MHZ.", icao="EPWA")
    result = fill_response(parsed)
    assert result["summary"] is not None


def test_fill_response_unknown_template_key_uses_generic():
    parsed = _make_parsed("totally_unknown_key")
    result = fill_response(parsed)
    # Falls back to generic template → no fill
    assert result["summary"] is None


# ---------------------------------------------------------------------------
# format_date
# ---------------------------------------------------------------------------

def test_format_date_valid_iso():
    result = format_date("2025-02-01T06:00:00+00:00")
    assert "Feb" in result or "2025" in result
    assert "UTC" in result


def test_format_date_none_returns_none():
    assert format_date(None) is None


def test_format_date_invalid_returns_raw():
    result = format_date("not-a-date")
    assert result == "not-a-date"


# ---------------------------------------------------------------------------
# inject_tooltips
# ---------------------------------------------------------------------------

def test_inject_tooltips_wraps_known_term():
    abbrevs = [{"term": "CLSD", "meaning": "Closed"}]
    result = inject_tooltips("RWY 29L CLSD FOR WORKS", abbrevs)
    assert "<abbr" in result
    assert "Closed" in result


def test_inject_tooltips_escapes_html():
    abbrevs = [{"term": "CLSD", "meaning": "Closed & sealed"}]
    result = inject_tooltips("<script>alert('xss')</script> CLSD", abbrevs)
    assert "<script>" not in result
    assert "&lt;script&gt;" in result


def test_inject_tooltips_longest_term_wins():
    abbrevs = [
        {"term": "CAT III", "meaning": "Category III operations"},
        {"term": "CAT", "meaning": "Category"},
    ]
    result = inject_tooltips("CAT III operations suspended", abbrevs)
    # CAT III should match before CAT
    assert "Category III" in result


def test_inject_tooltips_empty_abbrevs():
    result = inject_tooltips("RWY 29L CLSD", [])
    # No tooltips, but HTML-escaped
    assert "RWY" in result
    assert "<abbr" not in result


def test_inject_tooltips_special_chars_in_meaning():
    abbrevs = [{"term": "ATC", "meaning": 'Air Traffic "Control"'}]
    result = inject_tooltips("Contact ATC on freq", abbrevs)
    assert "&quot;" in result
