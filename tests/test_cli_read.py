"""The read command: point an agent at a filing from the command line.

The dry run is the part worth testing without a model -- it proves the page
selection and the text extraction the citations depend on, and it is what a
judge or a teammate runs first to see what the agent will be shown.
"""

from pathlib import Path

import pytest

from sanad.cli import main

FILINGS = Path(__file__).resolve().parent.parent / "data" / "filings" / "aldar"
PRESENTATION = FILINGS / "aldar-fy2025-results-presentation.pdf"

pytestmark = pytest.mark.skipif(
    not PRESENTATION.exists(), reason="real Aldar filing not downloaded"
)


def norm(text):
    return " ".join(text.split())


def test_dry_run_reports_the_pages_the_agent_would_be_shown(capsys):
    rc = main(["read", str(PRESENTATION), "--pages", "13,22", "--dry-run"])
    out = norm(capsys.readouterr().out)
    assert rc == 0
    assert "page 13" in out and "page 22" in out


def test_dry_run_makes_no_model_call(capsys):
    main(["read", str(PRESENTATION), "--pages", "13", "--dry-run"])
    assert "model" not in capsys.readouterr().out.lower()


def test_accepts_a_page_range(capsys):
    main(["read", str(PRESENTATION), "--pages", "13-15", "--dry-run"])
    out = norm(capsys.readouterr().out)
    assert "page 13" in out and "page 14" in out and "page 15" in out


def test_rejects_a_page_the_document_does_not_have(capsys):
    rc = main(["read", str(PRESENTATION), "--pages", "999", "--dry-run"])
    assert rc == 1
    assert "999" in capsys.readouterr().out


def test_rejects_an_unreadable_page_specification(capsys):
    rc = main(["read", str(PRESENTATION), "--pages", "thirteen", "--dry-run"])
    assert rc == 1


def test_reports_a_missing_file_rather_than_raising(capsys):
    rc = main(["read", str(FILINGS / "no-such-file.pdf"), "--dry-run"])
    assert rc == 1
    assert "no-such-file" in capsys.readouterr().out
