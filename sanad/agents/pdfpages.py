"""Filing text, kept attached to its page number.

Everything downstream cites pages, so this is deliberately dumb: no cleaning, no
reflowing, no merging. The text an agent sees is the text the citation check will
search, which means a verified quote can be found by a human opening that page.

Extraction is cached on disk. `sanad verify` runs every working skill, and the
bilingual cross-check reads two 35-page PDFs, which took the whole command past
two minutes -- long enough to hurt in a live demo, which is where it would be
noticed.

Extraction is pure: the same bytes always give the same text. So the cache is
keyed by the file's **content**, not its path. A document that is edited gets a
new key and is read again; two copies of one document share an entry. Nothing
here may ever be a reason to fail: a damaged or unwritable cache costs time,
never correctness.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Dict, Optional

from pypdf import PdfReader

CACHE_DIR = Path("data/cache/pages")
_SCHEMA = 1          # bump to retire every entry when extraction changes


def cache_key(path: str | Path) -> str:
    """A key from the file's bytes, so a rename cannot defeat it and an edit
    cannot survive it."""
    h = hashlib.sha256()
    h.update(str(_SCHEMA).encode())
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:32]


def _read_cache(key: str) -> Optional[Dict[int, str]]:
    f = CACHE_DIR / f"{key}.json"
    if not f.exists():
        return None
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        return {int(n): t for n, t in data["pages"].items()}
    except (json.JSONDecodeError, KeyError, ValueError, OSError):
        # A damaged entry is not worth diagnosing: extract again.
        return None


def _write_cache(key: str, pages: Dict[int, str]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_DIR / f"{key}.json.part"
    tmp.write_text(
        json.dumps({"schema": _SCHEMA,
                    "pages": {str(n): t for n, t in pages.items()}},
                   ensure_ascii=False),
        encoding="utf-8",
    )
    # Written aside and moved, so an interrupted run cannot leave a half file
    # that the next one would have to recognise as broken.
    tmp.replace(CACHE_DIR / f"{key}.json")


def _extract(path: str | Path) -> Dict[int, str]:
    reader = PdfReader(str(path))
    return {
        n: (reader.pages[n - 1].extract_text() or "")
        for n in range(1, len(reader.pages) + 1)
    }


def read_pages(
    path: str | Path,
    first: int = 1,
    last: Optional[int] = None,
    use_cache: bool = True,
) -> Dict[int, str]:
    """Return {1-based page number: text} for the pages requested.

    The whole document is extracted and cached once; a page range is a slice
    of that, so asking for two pages and later for five costs one extraction.
    """
    if first < 1:
        raise ValueError("pages are numbered from 1")

    pages = None
    key = None
    if use_cache:
        try:
            key = cache_key(path)
            pages = _read_cache(key)
        except OSError:
            key = None

    if pages is None:
        pages = _extract(path)
        if use_cache and key:
            try:
                _write_cache(key, pages)
            except OSError:
                pass        # the cache is an optimisation, never a dependency

    total = len(pages)
    last = total if last is None else min(last, total)
    return {n: pages[n] for n in range(first, last + 1) if n in pages}
