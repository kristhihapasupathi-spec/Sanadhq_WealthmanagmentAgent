"""Which group each company belongs to: the UAE and GCC home market, or Global holdings.

Global holdings are companies a UAE client commonly owns through a global portfolio.
They are read and answered in their own currency (US dollars) and are never mixed
with dirham figures.
"""

from __future__ import annotations

HOME = "UAE & GCC"
GLOBAL = "Global holdings"

# subject -> where it is listed / regulated
LISTING = {
    "apple": "United States", "microsoft": "United States", "nvidia": "United States",
    "amazon": "United States", "alphabet": "United States",
    "gfh": "Bahrain (DFM-listed)",
}
_GLOBAL = {"apple", "microsoft", "nvidia", "amazon", "alphabet"}


def group(subject: str) -> str:
    return GLOBAL if subject in _GLOBAL else HOME


def listing(subject: str) -> str:
    return LISTING.get(subject, "UAE")


def ordered(subjects, name=lambda s: s):
    """Home market first, then Global holdings; alphabetical by name within each."""
    return sorted(subjects, key=lambda s: (group(s) == GLOBAL, name(s).lower()))
