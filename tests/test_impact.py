"""The Impact page: measured numbers come from records, and conversations start empty."""

from ui import data


def test_measured_numbers_come_from_records():
    m = data.measured()
    assert m["facts"] == data.store_fact_count() > 0
    assert m["pages"] == data.pages_spent()
    assert m["runs"] == len(data.runs())
    assert set(m["outcomes"]) == {"answered", "breaches", "blocked", "refused"}


def test_interview_log_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "INTERVIEWS", tmp_path / "interviews.jsonl")
    assert data.interviews() == []                      # nothing invented
    assert data.record_interview({"role": "Compliance officer", "firm": "Family office", "pain": 4,
                                  "pilot": "Yes", "price": "Fair", "process": "Excel", "quote": ""})
    rows = data.interviews()
    assert len(rows) == 1 and rows[0]["pain"] == 4 and "logged" in rows[0]
    assert "name" not in rows[0]                        # no names are stored
