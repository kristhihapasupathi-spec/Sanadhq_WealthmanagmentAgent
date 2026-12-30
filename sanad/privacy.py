"""Keep personal data out of the files SANAD writes.

The conversation log and the decision log are meant to hold roles, firm types
and reasons, never a way to identify a person. A note typed in a hurry is
where an email address or a phone number slips in, so free text is checked
before it is written and refused if it carries one. The patterns are
deliberately broad: refusing a harmless string costs a retype, while storing a
real Emirates ID costs a breach of UAE Federal Decree-Law No. 45 of 2021.
"""

from __future__ import annotations

import re
from typing import List

_PATTERNS = (
    ("an email address", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("an Emirates ID number", re.compile(r"\b784[- ]?\d{4}[- ]?\d{7}[- ]?\d\b")),
    ("a phone number", re.compile(r"(?<!\w)(?:\+|00)?\d[\d\s().-]{7,}\d(?!\w)")),
    ("an IBAN", re.compile(r"\bAE\d{2}\s?(?:\d{4}\s?){4}\d{3}\b", re.I)),
)


def personal_data_in(text: str) -> List[str]:
    """What kinds of personal data `text` appears to contain; empty if none."""
    found = []
    for label, rx in _PATTERNS:
        if text and rx.search(text):
            found.append(label)
    return found


PRIVACY_NOTICE = (
    "SANAD stores no names. A conversation log keeps the person's role, firm type, their answers and, only "
    "if they agree, one sentence to quote without attribution. An email address given for a pilot is used "
    "only to arrange that pilot, is kept outside this software, and is deleted when the pilot is decided. "
    "To ask what is held or to have it deleted, write to {contact}."
)
