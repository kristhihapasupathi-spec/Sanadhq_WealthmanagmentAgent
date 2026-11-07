"""The Filings Reader agent: the first real agent loop in SANAD.

It reads a page, asks a model what financial facts are on it, and keeps only the
ones whose quoted sentence is genuinely on that page. A model that invents a
figure is caught here, before the figure can reach the calculator.
"""

from decimal import Decimal

from sanad.agents.filings import FilingsReader
from sanad.agents.llm import FakeModel

PAGES = {
    26: "Outstanding Debt (AED bn)  Bank debt 11.1  Sukuk 8.5  Gross debt 19.6",
}

ONE_FACT = """[{"key": "gross_debt", "value": "19.6", "unit": "AED_BN",
  "period": "FY2025", "quote": "Gross debt 19.6"}]"""


def read(model, pages=None):
    return FilingsReader(model).read_pages(pages or PAGES, doc="aldar-fy2025.pdf")


def test_extracts_a_fact_from_the_page():
    out = read(FakeModel([ONE_FACT]))
    assert [f.key for f in out.facts] == ["gross_debt"]
    assert out.facts[0].value == Decimal("19.6")


def test_records_the_page_the_fact_was_read_from():
    out = read(FakeModel([ONE_FACT]))
    assert out.facts[0].page == 26
    assert out.facts[0].doc == "aldar-fy2025.pdf"


def test_attributes_the_fact_to_the_agent_that_read_it():
    out = read(FakeModel([ONE_FACT]))
    assert out.facts[0].agent == "filings-reader"


def test_rejects_a_figure_whose_quote_is_not_on_the_page():
    invented = """[{"key": "net_profit", "value": "8.8", "unit": "AED_BN",
      "period": "FY2025", "quote": "Net profit for the year was AED 8.8 billion"}]"""
    out = read(FakeModel([invented, "[]"]))
    assert out.facts == []
    assert len(out.rejected) == 1
    assert out.rejected[0].key == "net_profit"
    assert "not on that page" in out.rejected[0].reason


def test_keeps_the_good_fact_when_another_in_the_same_reply_is_invented():
    mixed = """[{"key": "gross_debt", "value": "19.6", "unit": "AED_BN",
      "period": "FY2025", "quote": "Gross debt 19.6"},
     {"key": "net_profit", "value": "8.8", "unit": "AED_BN",
      "period": "FY2025", "quote": "invented sentence"}]"""
    out = read(FakeModel([mixed]))
    assert [f.key for f in out.facts] == ["gross_debt"]
    assert [r.key for r in out.rejected] == ["net_profit"]


def test_tolerates_a_reply_wrapped_in_a_code_fence():
    out = read(FakeModel(["```json\n" + ONE_FACT + "\n```"]))
    assert len(out.facts) == 1


def test_tolerates_prose_around_the_json():
    out = read(FakeModel(["Here is what I found:\n" + ONE_FACT + "\nThat is all."]))
    assert len(out.facts) == 1


def test_treats_an_empty_page_result_as_no_facts_not_an_error():
    out = read(FakeModel(["[]"]))
    assert out.facts == [] and out.rejected == []


def test_records_an_unparseable_reply_as_a_rejection_rather_than_crashing():
    out = read(FakeModel(["I could not read this page."]))
    assert out.facts == []
    assert len(out.rejected) == 1
    assert "could not be parsed" in out.rejected[0].reason


def test_rejects_a_fact_with_a_value_that_is_not_a_number():
    bad = """[{"key": "gross_debt", "value": "about twenty", "unit": "AED_BN",
      "period": "FY2025", "quote": "Gross debt 19.6"}]"""
    out = read(FakeModel([bad, "[]"]))
    assert out.facts == []
    assert "not a number" in out.rejected[0].reason


def test_rejects_a_fact_that_omits_its_quote():
    bad = """[{"key": "gross_debt", "value": "19.6", "unit": "AED_BN",
      "period": "FY2025"}]"""
    out = read(FakeModel([bad, "[]"]))
    assert out.facts == []
    assert out.rejected[0].reason


def test_asks_the_model_once_per_page():
    model = FakeModel(["[]", "[]"])
    FilingsReader(model).read_pages({26: "a", 27: "b"}, doc="d.pdf")
    assert len(model.asked) == 2


def test_tells_the_model_which_page_it_is_reading():
    model = FakeModel(["[]"])
    FilingsReader(model).read_pages({26: "text"}, doc="d.pdf")
    system, prompt = model.asked[0]
    assert "26" in prompt


def test_gives_the_model_the_page_text_to_read():
    model = FakeModel(["[]"])
    FilingsReader(model).read_pages({26: "Outstanding Debt (AED bn)"}, doc="d.pdf")
    assert "Outstanding Debt (AED bn)" in model.asked[0][1]


def test_skips_a_blank_page_without_spending_a_model_call():
    model = FakeModel([])
    out = FilingsReader(model).read_pages({26: "   \n  "}, doc="d.pdf")
    assert model.asked == [] and out.facts == []


def test_counts_the_work_it_did():
    out = read(FakeModel([ONE_FACT]))
    assert out.pages_read == 1
    assert out.model_calls == 1


def test_verified_facts_are_in_the_evidence_store():
    out = read(FakeModel([ONE_FACT]))
    assert out.store.get("gross_debt", "FY2025").value == Decimal("19.6")


# --- schema drift and self-correction -------------------------------------
# A real run against page 13 of Aldar's FY2025 presentation showed the model
# answering with its own field names ("metric") and no quote at all. The reader
# now normalises what it safely can, and challenges the model once on the rest.

def test_accepts_metric_as_an_alias_for_key():
    reply = """[{"metric": "Gross debt", "value": "19.6", "unit": "AED_BN",
      "period": "FY2025", "quote": "Gross debt 19.6"}]"""
    out = read(FakeModel([reply]))
    assert [f.key for f in out.facts] == ["gross_debt"]


def test_normalises_a_prose_label_into_a_stable_key():
    reply = """[{"metric": "Outstanding debt - Bank debt", "value": "11.1",
      "unit": "AED_BN", "period": "FY2025", "quote": "Bank debt 11.1"}]"""
    out = read(FakeModel([reply]))
    assert [f.key for f in out.facts] == ["outstanding_debt_bank_debt"]


def test_asks_again_when_every_entry_in_a_reply_was_refused():
    no_quotes = """[{"metric": "Debt", "value": "25187", "unit": "AED_MN",
      "period": "FY2025"}]"""
    good = """[{"key": "gross_debt", "value": "19.6", "unit": "AED_BN",
      "period": "FY2025", "quote": "Gross debt 19.6"}]"""
    model = FakeModel([no_quotes, good])
    out = read(model)
    assert len(model.asked) == 2
    assert [f.key for f in out.facts] == ["gross_debt"]


def test_the_second_attempt_tells_the_model_what_was_wrong_with_the_first():
    no_quotes = """[{"metric": "Debt", "value": "25187", "unit": "AED_MN",
      "period": "FY2025"}]"""
    model = FakeModel([no_quotes, "[]"])
    read(model)
    retry_prompt = model.asked[1][1]
    assert "no quote" in retry_prompt.lower()


def test_does_not_ask_again_when_the_page_genuinely_had_no_facts():
    model = FakeModel(["[]"])
    read(model)
    assert len(model.asked) == 1


def test_does_not_ask_again_when_at_least_one_fact_was_accepted():
    model = FakeModel([ONE_FACT])
    read(model)
    assert len(model.asked) == 1


def test_gives_up_after_one_retry_rather_than_looping():
    no_quotes = """[{"metric": "Debt", "value": "25187", "unit": "AED_MN",
      "period": "FY2025"}]"""
    model = FakeModel([no_quotes, no_quotes])
    out = read(model)
    assert len(model.asked) == 2
    assert out.facts == []
    assert out.retries == 1


def test_a_value_the_model_returned_as_a_list_is_refused_as_not_a_number():
    reply = """[{"key": "debt_maturities", "value": [1.1, 0.6], "unit": "AED_BN",
      "period": "FY2025", "quote": "Gross debt 19.6"}]"""
    out = read(FakeModel([reply, "[]"]))
    assert out.facts == []
    assert "was a list" in out.rejected[0].reason
