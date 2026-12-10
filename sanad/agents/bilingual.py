"""Cross-checking the Arabic and English versions of one filing.

A UAE listed company publishes the same accounts twice, in two languages, and
they are supposed to say the same thing. In practice nobody reads both: an
analyst reads one, and whatever differs in the other goes unnoticed until it
matters.

Two kinds of difference are worth a person's time, and this module looks for
exactly those, because a check that reports everything reports nothing.

**A separator swapped.** Arabic and English accounts both use Western digits
and the same grouping conventions, so the same figure should be written the
same way. Where one says 13,168 and the other 13.168, the digits agree and
the punctuation does not: almost certainly a typo, and read literally it is a
thousandfold error. The first live run over Emirates NBD's Q3 2026 statements
found one of these in the interest expense line.

**A period that does not match.** The same run found an Arabic page headed
"three months ended 30 September 2024" against an English page headed "nine
months ended 30 September 2026" -- a header left over from an earlier filing.

Everything else -- small integers, note numbers, page folios -- is ignored on
purpose. Figures present in one version only are reported, but quietly, since
the two layouts rarely break identically.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import List, Optional

# Arabic-Indic digits, which some filings set their figures in.
_ARABIC_INDIC = {ord("٠") + i: str(i) for i in range(10)}
# Eastern Arabic-Indic, used in Persian-influenced typesetting.
_EASTERN = {ord("۰") + i: str(i) for i in range(10)}

# A figure: digits with optional grouping and an optional fraction. Brackets
# are left off, because accounts write negatives in them and the pairing is
# on the digits.
_FIGURE = re.compile(r"\d[\d.,]*\d|\d")
_YEAR = re.compile(r"\b(19|20)\d{2}\b")


def westernise(text: str) -> str:
    """Arabic-Indic digits to Western ones, so both versions compare."""
    return text.translate(_ARABIC_INDIC).translate(_EASTERN)


def digits_of(token: str) -> str:
    """Just the digits, so 13,168 and (13.168) pair on the same key."""
    return re.sub(r"\D", "", westernise(token))


def to_decimal(token: str) -> Optional[Decimal]:
    """Read a figure as written: commas group, a point divides."""
    cleaned = westernise(token).strip().strip("()").replace(",", "")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def separator_twin(a: str, b: str) -> bool:
    """True when two figures share their digits but not their punctuation.

    This is the shape of the typo: same digits in the same order, one written
    with a comma and the other with a point. Identical spellings are not
    twins -- an exact match is agreement, not a finding.
    """
    a, b = westernise(a).strip(), westernise(b).strip()
    if a == b:
        return False
    swapped = a.translate(str.maketrans({",": ".", ".": ","}))
    return swapped == b


@dataclass
class Discrepancy:
    kind: str                 # separator | period | arabic_only | english_only
    page: int
    arabic: str = ""
    english: str = ""
    arabic_context: str = ""
    english_context: str = ""
    ratio: Optional[Decimal] = None
    note: str = ""

    def line(self) -> str:
        where = f"page {self.page}"
        if self.kind == "separator":
            return (f"{where}: Arabic writes {self.arabic}, English writes "
                    f"{self.english} — same digits, different separator"
                    + (f", a factor of {self.ratio.normalize():,f}" if self.ratio else ""))
        if self.kind == "period":
            return (f"{where}: the Arabic names {self.arabic} where the "
                    f"English names {self.english}")
        if self.kind == "arabic_only":
            return f"{where}: {self.arabic} appears only in the Arabic"
        return f"{where}: {self.english} appears only in the English"


def _context(text: str, token: str, width: int = 60) -> str:
    i = text.find(token)
    if i < 0:
        return ""
    return " ".join(text[max(0, i - width): i + len(token) + width].split())


def _figures(text: str) -> List[str]:
    """Figures worth comparing: not page folios, note numbers or years.

    A bare small integer in a filing is almost always a note reference or a
    page number, and flagging those buries the findings that matter.
    """
    out = []
    for m in _FIGURE.finditer(westernise(text)):
        tok = m.group(0)
        if not re.search(r"[.,]", tok):
            # a bare integer: keep it only if it is big enough to be money
            if len(tok) < 3:
                continue
            if _YEAR.fullmatch(tok):
                continue
        out.append(tok)
    return out


def compare_pages(arabic: str, english: str, page: int) -> List[Discrepancy]:
    """Find the differences on one page pair that a person should see."""
    found: List[Discrepancy] = []
    ar_text, en_text = westernise(arabic), westernise(english)

    ar_figs, en_figs = _figures(arabic), _figures(english)
    ar_set, en_set = set(ar_figs), set(en_figs)

    # 1. separator twins, which are the likeliest real typos
    paired_ar, paired_en = set(), set()
    for a in sorted(ar_set - en_set):
        for b in sorted(en_set - ar_set):
            if b in paired_en or not separator_twin(a, b):
                continue
            da, db = to_decimal(a), to_decimal(b)
            ratio = None
            if da and db and da != 0:
                big, small = max(da, db), min(da, db)
                if small != 0:
                    ratio = (big / small).normalize()
            found.append(Discrepancy(
                kind="separator", page=page, arabic=a, english=b,
                arabic_context=_context(ar_text, a),
                english_context=_context(en_text, b),
                ratio=ratio,
                note="same digits, different separator — likely a typo",
            ))
            paired_ar.add(a); paired_en.add(b)
            break

    # 2. the period named in each version's header
    ar_years = {m.group(0) for m in _YEAR.finditer(ar_text)}
    en_years = {m.group(0) for m in _YEAR.finditer(en_text)}
    if ar_years and en_years and not (ar_years & en_years):
        found.append(Discrepancy(
            kind="period", page=page,
            arabic=", ".join(sorted(ar_years)),
            english=", ".join(sorted(en_years)),
            arabic_context=" ".join(ar_text.split())[:140],
            english_context=" ".join(en_text.split())[:140],
            note="the two versions name different periods",
        ))

    # 3. figures in one version only, minus anything already paired above
    for a in sorted(ar_set - en_set - paired_ar):
        found.append(Discrepancy(kind="arabic_only", page=page, arabic=a,
                                 arabic_context=_context(ar_text, a)))
    for b in sorted(en_set - ar_set - paired_en):
        found.append(Discrepancy(kind="english_only", page=page, english=b,
                                 english_context=_context(en_text, b)))
    return found


@dataclass
class Review:
    """What a whole-document cross-check found."""

    pages: int = 0
    discrepancies: List[Discrepancy] = field(default_factory=list)

    def of_kind(self, kind: str) -> List[Discrepancy]:
        return [d for d in self.discrepancies if d.kind == kind]

    @property
    def serious(self) -> List[Discrepancy]:
        """The two kinds worth a person's attention."""
        return [d for d in self.discrepancies
                if d.kind in ("separator", "period")]


def compare_documents(arabic_pages, english_pages) -> Review:
    """Cross-check every page the two versions share."""
    review = Review()
    for page in sorted(set(arabic_pages) & set(english_pages)):
        review.pages += 1
        review.discrepancies += compare_pages(
            arabic_pages[page], english_pages[page], page)
    return review


@dataclass
class Pattern:
    """Many instances of one fault, reported once.

    The first live run raised 156 separate separator findings. That is not
    156 problems; it is one problem 156 times, and a reader handed 156 lines
    stops reading. A fault that repeats is a pattern, and what a person needs
    is the shape of it, how often, and a few examples to check.
    """

    kind: str
    count: int
    pages: List[int]
    examples: List[Discrepancy]
    headline: str


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def _separator_headline(hits: List[Discrepancy]) -> str:
    """Describe the separator findings from the findings themselves.

    This sentence used to be written out: it said every finding ran Arabic
    full stop to English comma, and that each was out by a factor of 1,000.
    The first real pair broke both halves. Emirates NBD's Arabic Q3 2026
    statements write 155 figures that way and one the other way round --
    Arabic 3,5 against English 3.5 -- and that one is out by a factor of 10,
    which this module had already recorded on the finding and the sentence
    ignored. A fixture could never have caught it, because a fixture has one
    direction and one ratio.

    It also never said the thing a reader most needs. A separator finding is
    raised only where the digits already agree, so nothing here is a figure
    stated at a different value. The risk is in how the figure reads, not in
    what it says, and saying so is the difference between a real finding and
    a false alarm repeated 156 times.
    """
    ar_stop = sum(1 for d in hits if "." in d.arabic and "," not in d.arabic)
    other = len(hits) - ar_stop
    ratios = sorted({d.ratio for d in hits if d.ratio is not None})

    if other and ar_stop:
        where = (f"{ar_stop} where the Arabic uses a full stop against the "
                 f"English comma, and {other} the other way round")
    elif other:
        where = f"all {other} where the English uses a full stop against the Arabic comma"
    else:
        where = (f"all {ar_stop} where the Arabic uses a full stop against the "
                 f"English comma")

    if len(ratios) == 1:
        risk = f"Read literally each is out by a factor of {ratios[0]:,.0f}."
    elif ratios:
        spread = ", ".join(f"{r:,.0f}" for r in ratios)
        risk = (f"Read literally they are out by factors of {spread}.")
    else:
        risk = ""

    n = len(hits)
    return (f"{n} {_plural(n, 'figure is', 'figures are')} punctuated "
            f"differently in the two versions: {where}. The digits agree in "
            f"every case, so no value differs between them. {risk}").strip()


def patterns(review: "Review", min_run: int = 5) -> List[Pattern]:
    """Group a review's findings into faults rather than instances."""
    out: List[Pattern] = []
    for kind in ("separator", "period"):
        hits = review.of_kind(kind)
        if not hits:
            continue
        pages = sorted({d.page for d in hits})
        if kind == "separator":
            head = _separator_headline(hits)
        else:
            head = (f"{len(hits)} page(s) name a different period in the two "
                    f"versions.")
        out.append(Pattern(kind=kind, count=len(hits), pages=pages,
                           examples=hits[:4], headline=head))
    return out
