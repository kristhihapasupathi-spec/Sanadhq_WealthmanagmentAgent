"""The interview summary is real, consistent, and shown on the Impact page."""
from ui import data


def test_feedback_file_is_consistent():
    fb = data.interview_feedback()
    assert fb["interviews"] == 4
    assert len(fb["changes"]) == 8
    for c in fb["changes"]:
        assert c["asked"] and c["changed"] and c["status"]
    # nothing that identifies a person, and no rating is claimed for these interviews
    assert "@" not in str(fb)
    assert all(set(c) == {"asked", "changed", "status"} for c in fb["changes"])


def test_impact_page_counts_the_interviews():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_string("from ui.views import impact\nimpact.render()").run(timeout=60)
    assert not at.exception
    tabs = [t.label for t in at.tabs]
    assert any(label.startswith("Customer conversations · 4") for label in tabs), tabs
