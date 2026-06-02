"""
Meta-tests verifying the messages.py contract:
  1. All critical error Msg keys are referenced in application source files.
  2. Route handlers contain no hardcoded error-detail strings (they use Msg.*).
"""
import pathlib
import re

from app.messages import Msg

_BACKEND = pathlib.Path(__file__).parent.parent


def _src(*relpath: str) -> str:
    return (_BACKEND.joinpath(*relpath)).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# All critical keys are used somewhere in the application
# ---------------------------------------------------------------------------

def test_critical_message_keys_used_in_source():
    sources = "\n".join([
        _src("app", "main.py"),
        _src("app", "security.py"),
        _src("app", "models.py"),
        _src("app", "llm_fallback.py"),
    ])

    critical = [
        "NOT_FOUND_SHARE",
        "NOT_FOUND_ICAO",
        "VALIDATION_EMPTY",
        "VALIDATION_BOTH",
        "VALIDATION_TOO_LONG",
        "VALIDATION_ICAO_FORMAT",
        "VALIDATION_LANGUAGE",
        "RATE_LIMIT_USER",
        "RATE_LIMIT_AI",
        "AI_ERROR",
        "AI_HALLUCINATION",
        "AI_TIMEOUT",
        "SERVICE_UNAVAILABLE",
    ]

    missing = [k for k in critical if f"Msg.{k}" not in sources]
    assert not missing, f"Message keys not referenced in application code: {missing}"


# ---------------------------------------------------------------------------
# No hardcoded detail strings in route handlers
# ---------------------------------------------------------------------------

def test_no_hardcoded_detail_strings_in_main():
    main_src = _src("app", "main.py")

    # Find HTTPException(...detail="hardcoded string") patterns
    hardcoded = re.findall(
        r'HTTPException\([^)]*detail\s*=\s*"([^"]+)"',
        main_src,
    )
    assert not hardcoded, f"Hardcoded error strings in main.py: {hardcoded}"


# ---------------------------------------------------------------------------
# Msg class attributes are all non-empty strings
# ---------------------------------------------------------------------------

def test_all_msg_values_are_non_empty_strings():
    for attr in dir(Msg):
        if attr.startswith("_"):
            continue
        value = getattr(Msg, attr)
        assert isinstance(value, str), f"Msg.{attr} is not a str"
        assert value.strip(), f"Msg.{attr} is an empty string"
