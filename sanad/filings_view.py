"""What a cited page is, in words a reader can check.

A citation used to be a file name and a PDF page number. That is enough for a
machine and not for a person: "p49" does not say that the page is Microsoft's
income statement, that the printed report calls it page 48, or that the figures
on it are in millions. This module adds that, and only from the page itself.

**The page index.** `build_index` opens each cited PDF on the operator's
machine and, for every page a figure came from, keeps four things: the printed
page number, the heading the page opens with, which financial statement the
heading names, and the unit and period lines printed under it. No model is
called. The index is saved to `data/evidence/page-index.json`, which holds
headings and numbers only, so the hosted app can describe pages without the
PDFs, which are never redistributed.

**Never assumed.** A statement is named only when a heading on the page names
it, or when the page sits inside a notes section whose heading was seen on an
earlier page; the `basis` field says which. Anything else is "not identified".
Two documents with similar names are compared on what was read from them, and
SANAD does not guess whether one is regional, consolidated, restated or
translated unless the documents say so.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from sanad.labels import figure, when

INDEX = Path("data/evidence/page-index.json")

BALANCE = "Balance sheet"
INCOME = "Income statement"
COMPREHENSIVE = "Statement of comprehensive income"
CASHFLOW = "Cash flow statement"
EQUITY = "Statement of changes in equity"
NOTES = "Notes to the financial statements"
CAPITAL = "Regulatory capital disclosure"
MDA = "Management discussion"
SLIDES = "Presentation"
UNKNOWN = "Not identified"

# Order matters: "comprehensive income" must win over "income statement".
_HEADINGS: Sequence[Tuple[str, re.Pattern]] = (
    (COMPREHENSIVE, re.compile(r"comprehensive\s+income", re.I)),
    (CASHFLOW, re.compile(r"cash\s*flows?\b", re.I)),
    (EQUITY, re.compile(r"changes\s+in\s+(?:shareholders'?|stockholders'?|)\s*equity|stockholders['’]?\s+equity\s+statements", re.I)),
    (BALANCE, re.compile(r"balance\s+sheets?|statements?\s+of\s+financial\s+position|financial\s+position", re.I)),
    (INCOME, re.compile(r"income\s+statements?|statements?\s+of\s+(?:profit\s+or\s+loss|income|operations|earnings)|profit\s+or\s+loss", re.I)),
    (NOTES, re.compile(r"notes\s+to\s+(?:the\s+)?(?:[a-z]+\s+){0,5}financial\s+(?:statements|information)", re.I)),
    (CAPITAL, re.compile(r"capital\s+adequacy|basel\s+i{2,3}|pillar\s+3|risk[- ]weighted\s+assets", re.I)),
    (MDA, re.compile(r"management['’]?s\s+discussion|md&a", re.I)),
    # Arabic statements, as UAE issuers title them.
    (COMPREHENSIVE, re.compile(r"الدخل\s+الشامل")),
    (CASHFLOW, re.compile(r"التدفقات\s+النقدية")),
    (EQUITY, re.compile(r"التغيرات\s+في\s+حقوق\s+الملكية")),
    (BALANCE, re.compile(r"المركز\s+المالي")),
    (INCOME, re.compile(r"بيان\s+(?:الدخل|الأرباح\s+أو\s+الخسائر)")),
    (NOTES, re.compile(r"إيضاحات|الإيضاحات")),
    (CAPITAL, re.compile(r"كفاية\s+رأس\s+المال")),
    (NOTES, re.compile(r"^note\s+\d+\b", re.I)),
)
_UNIT = re.compile(r"\((?:[^()]*\b)?in\s+(thousands|millions|billions)\b[^()]*\)|\b(AED|USD|US\$)\s*['’]?\s*(000|mn|m|bn)\b", re.I)
_MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
_PERIOD = re.compile(rf"(?:years?|six\s+months|nine\s+months|three\s+months|quarter|period)\s+ended\s+(?:{_MONTH}\s+\d{{1,2}}|\d{{1,2}}\s+{_MONTH})"
                     rf"|as\s+(?:at|of)\s+(?:{_MONTH}\s+\d{{1,2}}|\d{{1,2}}\s+{_MONTH})|\b{_MONTH}\s+\d{{1,2}},", re.I)
_INT = re.compile(r"^\d{1,4}$")


@dataclass(frozen=True)
class PageInfo:
    pdf: int
    printed: Optional[int]
    title: str
    statement: str
    basis: str          # "heading on the page", "inside the notes that begin on page N", "no heading recognised"
    unit: str = ""
    period: str = ""


def _lines(text: str) -> List[str]:
    return [" ".join(l.split()) for l in (text or "").splitlines() if l.strip()]


def _heading_like(l: str) -> bool:
    """Short, not a bullet, not a footnote, not a contents line ending in a page number."""
    return (len(l) <= 90 and len(l.split()) <= 14 and not l.startswith(("•", "-", "–", "*"))
            and not l[:1].islower()
            and not re.search(r"refers?\s+to|see\s+note|accompanying|included\s+w", l, re.I)
            and not re.search(r"\s\d{1,3}$", l)              # a contents line: "... Financial Position 153"
            and not re.search(r"\d{1,3}(?:,\d{3})+", l))      # a table row with an amount in it


def classify(lines: Sequence[str]) -> Tuple[str, str]:
    """(statement, heading) from the first lines of a page; UNKNOWN if no heading names one."""
    # The first heading-like line that names a statement wins: a title sits above its line items.
    for l in (l for l in lines[:14] if _heading_like(l)):
        for statement, rx in _HEADINGS:
            if rx.search(l):
                return statement, l
    return UNKNOWN, ""


def _names_statement(l: str) -> bool:
    return any(rx.search(l) for _, rx in _HEADINGS)


def _running(pages: Sequence[str]) -> set:
    """Lines printed at the top of many pages: the issuer's name, 'PART II', a report title."""
    norm = lambda l: re.sub(r"\d+", "#", l)
    # A repeated statement title ("Notes to the consolidated financial statements") is kept: it says what the page is.
    seen = Counter(norm(l) for t in pages for l in set(_lines(t)[:3]) if not _names_statement(l))
    return {k for k, n in seen.items() if n >= max(3, len(pages) // 4)}


def _title(lines: Sequence[str], heading: str) -> str:
    if heading:
        return heading[:90]
    for l in lines[:10]:
        if (4 <= len(l) <= 90 and not _INT.match(l) and re.search(r"[A-Za-z؀-ۿ]{3}", l)
                and not l[:1].islower() and not re.search(r"[a-z][A-Z][a-z]", l)):
            return l
    return ""


def printed_numbers(pages: Sequence[str]) -> Dict[int, Optional[int]]:
    """Printed page number per PDF page (1-based), found where the document prints it.

    A page's candidates are the bare integers in its first and last four lines.
    The document's offset (PDF page minus printed page) is the most common one
    among all candidates; a page gets a printed number only if it has the
    candidate that fits that offset, so a stray "2025" or table total is ignored.
    """
    cands: Dict[int, List[int]] = {}
    for n, text in enumerate(pages, 1):
        ls = _lines(text)
        edge = ls[:4] + ls[-4:]
        cands[n] = [int(l) for l in edge if _INT.match(l) and 0 < int(l) <= 2000]
    offsets = Counter(n - c for n, cs in cands.items() for c in set(cs))
    if not offsets:
        return {n: None for n in cands}
    offset, votes = offsets.most_common(1)[0]
    if votes < max(2, len(pages) // 10):
        return {n: None for n in cands}
    return {n: (n - offset if (n - offset) in cs else None) for n, cs in cands.items()}


def index_pages(pages: Sequence[str], wanted: Iterable[int]) -> Dict[int, PageInfo]:
    """Describe the `wanted` pages (1-based) of one document from its page texts."""
    wanted = sorted(set(wanted))
    printed = printed_numbers(pages)
    out, notes_from, primary_seen = {}, None, False
    numbered = re.compile(r"^\d{1,2}\.?\s+[A-Z][a-z]+(?:[ ,&-]+[A-Za-z]+){0,8}$")
    last = max(wanted) if wanted else 0
    running = _running(pages)
    for n in range(1, min(last, len(pages)) + 1):
        ls = [l for l in _lines(pages[n - 1]) if re.sub(r"\d+", "#", l) not in running]
        statement, heading = classify(ls)
        if statement in (BALANCE, INCOME, CASHFLOW, EQUITY, COMPREHENSIVE):
            primary_seen = True
        if statement == UNKNOWN and primary_seen and any(numbered.match(l) for l in ls[:6]):
            # "23 Zakat payable": a numbered note heading, after the primary statements have been printed.
            statement, heading = NOTES, next(l for l in ls[:6] if numbered.match(l))
            numbered_basis = True
        else:
            numbered_basis = False
        if statement == NOTES:
            notes_from = n
        elif statement != UNKNOWN:
            notes_from = None if statement != CAPITAL else notes_from
        if n not in wanted:
            continue
        basis = ("a numbered note heading after the primary statements" if numbered_basis
                 else "heading on the page" if statement != UNKNOWN else "no heading recognised")
        if statement == UNKNOWN and notes_from:
            statement, basis = NOTES, f"inside the notes that begin on PDF page {notes_from}"
        head = " ".join(ls[:12])
        u, p = _UNIT.search(head), _PERIOD.search(head)
        out[n] = PageInfo(pdf=n, printed=printed.get(n), title=_title(ls, heading), statement=statement,
                          basis=basis, unit=u.group(0).strip("()") if u else "", period=p.group(0) if p else "")
    return out


def build_index(store, filings: Path = Path("data/filings"), out: Path = INDEX) -> dict:
    """Read the cited pages of every local filing and write the index. Returns it."""
    from pypdf import PdfReader
    wanted: Dict[Tuple[str, str], set] = defaultdict(set)
    for f in store.all():
        wanted[(f.subject, f.doc)].add(int(f.page))
    index = load(out)
    for (subject, doc), pages in sorted(wanted.items()):
        path = next(iter(sorted(Path(filings).glob(f"*/{doc}"))), None)
        if path is None:
            continue
        reader = PdfReader(str(path))
        texts = [(p.extract_text() or "") for p in reader.pages]
        info = index_pages(texts, pages)
        lang = "Arabic" if sum(bool(re.search(r"[؀-ۿ]", t)) for t in texts[:20]) > 10 else "English"
        index[doc] = {"subject": subject, "pages_in_file": len(texts), "language": lang,
                      "pages": {str(k): v.__dict__ for k, v in sorted(info.items())}}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(index, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return index


def load(path: Path = INDEX) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def page(index: dict, doc: str, pdf_page: int) -> Optional[PageInfo]:
    raw = index.get(doc, {}).get("pages", {}).get(str(pdf_page))
    return PageInfo(**raw) if raw else None


# ── reading a figure aloud ───────────────────────────────────────────────────
_SCALE = {"_000": ("thousand", Decimal(1000)), "_MN": ("million", Decimal(10) ** 6), "_BN": ("billion", Decimal(10) ** 9)}
_PLAIN = {"PERCENT": "%", "TIMES": "x"}


def readable(value: Decimal, unit: str) -> str:
    """281724 USD_MN -> 'USD 281.7 billion'. Never changes the number, only how it is said."""
    value = Decimal(value)
    if unit in _PLAIN:
        return f"{value:,}{_PLAIN[unit]}"
    if unit == "YEARS":
        return f"{value:,} years"
    ccy, _, suffix = unit.partition("_")
    if suffix:
        word, mult = _SCALE.get("_" + suffix, ("", Decimal(1)))
        base = value * mult
    else:
        word, base = "", value
    if ccy in ("AED", "USD", "EUR", "GBP", "BHD", "SAR") or suffix:
        for name, size in (("billion", Decimal(10) ** 9), ("million", Decimal(10) ** 6)):
            if abs(base) >= size:
                return f"{ccy} {base / size:,.1f} {name}"
        return f"{ccy} {base:,.2f}" if base != base.to_integral_value() else f"{ccy} {base:,.0f}"
    return f"{value:,} {unit}".strip()


def as_printed(value: Decimal, unit: str) -> str:
    """The figure as the filing printed it: '281,724 (USD millions)'."""
    ccy, _, suffix = unit.partition("_")
    word = {"000": "thousands", "MN": "millions", "BN": "billions"}.get(suffix)
    return f"{Decimal(value):,} ({ccy} {word})" if word else readable(value, unit)


def period_words(period: str, info: Optional[PageInfo] = None) -> str:
    """FY2025 -> 'financial year 2025' (with the page's own period line where one was read)."""
    m = re.fullmatch(r"FY(\d{4})", period)
    if m:
        year = m.group(1)
        ended = re.search(rf"ended\s+(?:({_MONTH})\s+(\d{{1,2}})|(\d{{1,2}})\s+({_MONTH}))", info.period, re.I) \
            if info and info.period else None
        if ended:
            month, d = (ended.group(1), ended.group(2)) if ended.group(1) else (ended.group(4), ended.group(3))
            # The fiscal-year label is the company's own; the end date comes from the page heading.
            return f"financial year {year} (year ended {int(d)} {month.title()[:3]})"
        return f"financial year {year}"
    m = re.fullmatch(r"([HQ]\d)-?(\d{4})", period)
    if m:
        return {"H1": "first half", "H2": "second half", "Q1": "first quarter", "Q2": "second quarter",
                "Q3": "third quarter", "Q4": "fourth quarter"}[m.group(1)] + f" {m.group(2)}"
    m = re.fullmatch(r"(\d{1,2})M-?(\d{4})", period)
    if m:
        return f"{m.group(1)} months to date, {m.group(2)}"
    if period.startswith("AT-"):
        return "as at " + when(period)
    return period


@dataclass(frozen=True)
class Described:
    figure: str
    value: str
    printed: str
    period: str
    statement: str
    statement_basis: str
    document: str
    pdf_page: int
    printed_page: Optional[int]
    page_title: str
    quote: str

    def where(self) -> str:
        pp = f", printed page {self.printed_page}" if self.printed_page else ""
        return f"{self.document}, PDF page {self.pdf_page}{pp}"


def describe(fact, index: dict) -> Described:
    info = page(index, fact.doc, int(fact.page))
    return Described(
        figure=figure(fact.key), value=readable(fact.value, fact.unit), printed=as_printed(fact.value, fact.unit),
        period=period_words(fact.period, info), statement=info.statement if info else UNKNOWN,
        statement_basis=info.basis if info else "page not indexed", document=fact.doc,
        pdf_page=int(fact.page), printed_page=info.printed if info else None,
        page_title=info.title if info else "", quote=" ".join((fact.quote or "").split()))


def page_summary(doc: str, pdf_page: int, facts: Sequence, index: dict) -> str:
    """One line on what a cited page contains."""
    info = page(index, doc, pdf_page)
    here = [f for f in facts if f.doc == doc and int(f.page) == pdf_page]
    names = sorted({figure(f.key) for f in here})
    shown = ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
    if not info:
        return f"PDF page {pdf_page}: {len(here)} figures read ({shown}). Page not indexed yet."
    pp = f" (printed page {info.printed})" if info.printed else ""
    what = ("the " + info.statement.lower() if info.statement != UNKNOWN
            else f"a page of a {kind_of(doc).lower()} whose heading names no financial statement")
    title = f" headed “{info.title}”" if info.title and info.title.lower() != info.statement.lower() else ""
    unit = f"; amounts {info.unit}" if info.unit else ""
    return f"PDF page {pdf_page}{pp} is {what}{title}{unit}. {len(here)} figures read from it: {shown}."


# ── similar documents ────────────────────────────────────────────────────────
_KINDS = (("Annual report", r"annual[- ]?report|\bar\d{4}|\bar\b"), ("Annual report (10-K)", r"10-?k"),
          ("Financial statements", r"\bfs\b|financial[-_ ]statements"), ("Results presentation", r"presentation|deck"),
          ("Press release", r"press"), ("Earnings call", r"call|transcript"), ("Results", r"results"),
          ("AGM report", r"agm"))


def kind_of(doc: str) -> str:
    low = doc.lower()
    for kind, rx in _KINDS:
        if re.search(rx, low):
            return kind
    return "Document"


def _stem(doc: str) -> str:
    s = re.sub(r"\.pdf$", "", doc.lower())
    s = re.sub(r"(arabic|english|full|_en|_ar|-en|-ar)\b", "", s)
    return re.sub(r"[^a-z]+", " ", s).strip()


@dataclass(frozen=True)
class DocCompare:
    subject: str
    documents: Tuple[str, ...]
    explanation: List[str]


def similar_documents(facts: Sequence, index: dict) -> List[DocCompare]:
    """Documents of one company whose names differ only in year, language or wording, compared on evidence."""
    by_doc: Dict[str, list] = defaultdict(list)
    for f in facts:
        by_doc[f.doc].append(f)
    groups: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for doc, fs in by_doc.items():
        groups[(fs[0].subject, _stem(doc))].append(doc)
    # Two documents of the same kind for the same company are "similar" even when their stems differ.
    kinds: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for doc, fs in by_doc.items():
        kinds[(fs[0].subject, kind_of(doc))].append(doc)
    seen, out = set(), []
    for (subject, _), docs in list(groups.items()) + list(kinds.items()):
        docs = tuple(sorted(set(docs)))
        if len(docs) < 2 or docs in seen:
            continue
        seen.add(docs)
        out.append(DocCompare(subject, docs, _explain(docs, by_doc, index)))
    return out


def _explain(docs: Sequence[str], by_doc: Dict[str, list], index: dict) -> List[str]:
    lines = []
    for d in docs:
        fs = by_doc[d]
        meta = index.get(d, {})
        lang = f", {meta['language']}" if meta.get("language") else ""
        size = f", {meta['pages_in_file']} pages" if meta.get("pages_in_file") else ""
        periods = sorted({f.period for f in fs})
        lines.append(f"{d}: {kind_of(d)}{lang}{size}; {len(fs)} figures read for "
                     + ", ".join(period_words(p) for p in periods[:4]) + ("…" if len(periods) > 4 else "") + ".")
    a, b = docs[0], docs[1]
    ka = {(f.key, f.period): f for f in by_doc[a]}
    kb = {(f.key, f.period): f for f in by_doc[b]}
    common = set(ka) & set(kb)
    agree = sum(1 for k in common if _same(ka[k], kb[k]))
    if common:
        lines.append(f"{len(common)} figures appear in both: {agree} agree, {len(common) - agree} differ"
                     + (" (the differences go to a person on the Approvals page)." if agree < len(common) else "."))
    else:
        lines.append("No figure was read from both, so SANAD cannot say how they relate.")
    la, lb = index.get(a, {}).get("language"), index.get(b, {}).get("language")
    if la and lb and la != lb:
        lines.append(f"The text is in {la} in one and {lb} in the other; whether one is a translation of the "
                     "other is checked figure by figure, not assumed.")
    lines.append("SANAD does not assume one covers a region, the group, or a restated version: only what the "
                 "documents print is compared.")
    return lines


def _same(x, y) -> bool:
    from sanad.agents.evidence import SCALES
    sx, sy = SCALES.get(x.unit), SCALES.get(y.unit)
    if sx is not None and sy is not None and x.unit[:3] == y.unit[:3]:
        return Decimal(x.value) * sx == Decimal(y.value) * sy
    return x.unit == y.unit and Decimal(x.value) == Decimal(y.value)


# ── similar figures ──────────────────────────────────────────────────────────
_QUALIFIERS = {"attributable": "attributable to the owners only", "total": "the total line",
               "after": "after tax", "before": "before tax", "adjusted": "an adjusted (non-IFRS/GAAP) measure",
               "underlying": "an underlying measure", "gross": "gross", "net": "net of deductions",
               "operating": "operating only", "group": "the group", "diluted": "diluted", "basic": "basic"}


@dataclass(frozen=True)
class FigureCompare:
    subject: str
    period: str
    figures: List[Described]
    reasons: List[str]


_IGNORE = {"of", "the", "for", "year", "period", "tax"}


def _base(key: str) -> Tuple[str, ...]:
    """The concept a key names once its qualifiers are set aside: net_profit_attributable_to_owners -> ('profit',)."""
    words = key.split("_")
    if "attributable" in words:
        words = words[:words.index("attributable") + 1]
    keep_timing = "tax" not in words      # "after 2031" is a date, "after tax" a qualifier
    return tuple(w for w in words if w not in _IGNORE
                 and (w not in _QUALIFIERS or (keep_timing and w in ("after", "before"))))


def similar_figures(facts: Sequence, index: dict) -> List[FigureCompare]:
    """Figures in one period that name the same concept, or the same line in two documents, and differ.

    Each is described with its statement and page, and the reasons list says what the names and statements
    show about the difference. Where they show nothing, the list says that too: no reason is invented.
    """
    groups: Dict[Tuple[str, str, Tuple[str, ...]], list] = defaultdict(list)
    for f in facts:
        b = _base(f.key)
        if b:
            groups[(f.subject, f.period, b)].append(f)
    out = []
    for (subject, period, _), fs in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        distinct: Dict[Tuple[str, str], object] = {}
        for f in fs:
            distinct.setdefault((f.key, f.doc), f)
        fs = list(distinct.values())
        if len(fs) < 2 or len({_amount(f) for f in fs}) < 2:
            continue
        reasons = []
        for f in fs:
            words = f.key.split("_")
            extra = [q for w, q in _QUALIFIERS.items() if w in words and (w not in ("after", "before") or "tax" in words)]
            info = page(index, f.doc, int(f.page))
            where = (f"the {info.statement.lower()}" if info and info.statement != UNKNOWN
                     else "a page whose statement is not identified")
            reasons.append(f"{figure(f.key)}: " + (", ".join(extra) if extra else "no qualifier in its name")
                           + f"; from {where} of {f.doc}" + (f" ({f.note})" if f.note else "") + ".")
        if len({f.key for f in fs}) == 1:
            reasons.append("The same line differs between documents. SANAD does not pick one: the conflict goes "
                           "to a person on the Approvals page.")
        if len({f.unit for f in fs}) > 1:
            reasons.append("They are printed in different units; the comparison converts them first.")
        reasons.append("Where the names, statements and notes above do not explain a difference, it is not "
                       "explained: check the cited pages.")
        out.append(FigureCompare(subject, period, [describe(f, index) for f in fs][:6], reasons[:8]))
    return out


def _amount(f) -> Decimal:
    from sanad.agents.evidence import SCALES
    return Decimal(f.value) * SCALES.get(f.unit, Decimal(1))
