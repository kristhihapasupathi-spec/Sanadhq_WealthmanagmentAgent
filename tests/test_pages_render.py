"""Every page renders without an error, in demo mode and out of it, and says what it must say."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
real = pytest.mark.skipif(not (ROOT / "data/evidence/sanad.db").exists(), reason="the evidence store is not present")

PAGE = '''
import os, sys
os.environ["SANAD_DEMO"] = %r
sys.path.insert(0, %r)
import importlib
from sanad import config
importlib.reload(config)
from ui import data, theme
importlib.reload(data)
from ui.components import footer, notices
theme.inject()
notices()
from ui.views import %s as view
view.render()
footer()
'''

VIEWS = ["overview", "approvals", "companies", "tax", "tasks", "agents", "documents", "impact", "activity",
         "safety", "settings"]


def run(view: str, demo: str):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_string(PAGE % (demo, str(ROOT), view), default_timeout=180)
    at.run()
    return at


def text(at) -> str:
    return " ".join(m.value for m in at.markdown)


@real
@pytest.mark.parametrize("view", VIEWS)
def test_page_renders_in_demo_mode_with_banner_and_disclaimer(view):
    at = run(view, "1")
    assert not at.exception, [e.value for e in at.exception]
    t = text(at)
    assert "Public demo" in t
    assert "Not investment, tax or legal advice" in t
    assert "never sent" in t


@real
@pytest.mark.parametrize("view", ["approvals", "impact", "tax", "documents"])
def test_page_renders_outside_demo_mode_without_the_banner(view):
    at = run(view, "0")
    assert not at.exception, [e.value for e in at.exception]
    assert "Public demo" not in text(at)


@real
def test_tax_view_shows_three_categories_and_not_advice():
    at = run("tax", "1")
    t = text(at)
    for word in ("Taxable", "Tax-exempt", "Tax-uncertain", "Not tax advice"):
        assert word in t
    at.selectbox[0].set_value("Sample global portfolio (fictional)").run()
    assert not at.exception
    assert "USD 60,000" in " ".join(w.value for w in at.warning)


@real
def test_documents_similar_tab_renders_for_microsoft():
    at = run("documents", "1")
    sel = [s for s in at.selectbox if s.key == "sim-co"][0]
    sel.set_value("microsoft").run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Figures that sound alike" in text(at)
