"""Every setting that used to be repeated in three places, in one place.

Each value can be overridden by an environment variable of the same name with a
``SANAD_`` prefix, so a deployment changes behaviour without editing code. A
value that is not overridden keeps the default written here.

Demo mode decides whether decisions can be recorded. The public app runs in demo
mode, because anyone with the link can open it and nobody is signed in: an
"Approve" pressed there must not look like a real compliance decision. It is on
when ``SANAD_DEMO`` says so, and otherwise switches itself on when the code runs
from Streamlit Community Cloud's checkout path (``/mount/src``).
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


def _env(name: str, default: str) -> str:
    return os.environ.get(f"SANAD_{name}", default).strip()


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(f"SANAD_{name}", "").strip().lower()
    if raw in _TRUE:
        return True
    if raw in _FALSE:
        return False
    return default


def _int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


def on_hosted_demo() -> bool:
    """True when running from Streamlit Community Cloud's checkout."""
    return str(ROOT).replace("\\", "/").startswith("/mount/src")


# The one model SANAD calls, and only from the Filings Reader.
MODEL = _env("MODEL", "claude-opus-5-5")
# How the model is reached: claude-code (development), anthropic-api (commercial), or none.
MODEL_PROVIDER = _env("MODEL_PROVIDER", "claude-code")
# Pages the model may read, in total, across every run. Raising it is a person's decision.
PAGE_CAP = _int("PAGE_CAP", 100)
# Where the Office page links "Full analysis in the app".
APP_URL = _env("APP_URL", "https://sanad-uae.streamlit.app").rstrip("/")
# Public demo: decisions are shown but not recorded.
DEMO = _flag("DEMO", on_hosted_demo())
# Who to write to about personal data. A placeholder until the team sets a real inbox.
PRIVACY_CONTACT = _env("PRIVACY_CONTACT", "privacy@[set-before-launch]")

# Wording shown wherever analysis is shown. Kept here so every surface says the same thing.
DISCLAIMER = ("Automated analysis of published company filings. Not investment, tax or legal advice. "
              "Check every figure against the cited page before relying on it.")
AI_DISCLOSURE = ("SANAD sends pages of published filings, and nothing else, to an external AI model "
                 f"({MODEL}, Anthropic). Client files, calculations and suitability rules stay on this "
                 "machine and are never sent.")
DEMO_NOTICE = ("Public demo with sample data. The client, the token and every approval are fictional, "
               "and decisions are not recorded.")
