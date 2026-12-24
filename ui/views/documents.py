"""Documents: every filing read, its standing, and every figure taken from it."""

from __future__ import annotations

from html import escape

import streamlit as st

from ui import data
from ui.components import header, html, metric, section


def render() -> None:
    header("Documents", "Every filing SANAD has read, how much weight it carries when sources disagree, and every "
                        "figure taken from it with the page and the quote. A figure is stored only if its quote "
                        "is found on the page it cites.", crumbs=["Evidence"])
    docs = data.documents()
    if not docs:
        html('<div class="empty"><b>No documents have been read</b>The evidence store is empty on this machine.</div>')
        return
    facts_total = sum(d["facts"] for d in docs)
    c = st.columns(4)
    with c[0]:
        metric("Documents", str(len(docs)), "Filings with at least one stored figure.")
    with c[1]:
        metric("Companies", str(len({d['subject'] for d in docs})), "Six UAE-listed, five US.")
    with c[2]:
        metric("Cited figures", f"{facts_total:,}", "Each with document, page and verified quote.")
    with c[3]:
        metric("AI pages read", str(data.pages_spent()), "Pages charged to the budget. Older figures were read "
               "before the ledger began and carry no page charge.", sub=f"/ {data.PAGE_CAP}")

    tab_docs, tab_facts = st.tabs(["Library", "Figure search"])
    with tab_docs:
        f1, f2, f3 = st.columns([2, 1, 1])
        q = f1.text_input("Search documents", placeholder="File name", key="doc-q")
        comp = f2.selectbox("Company", ["All"] + sorted({d["company"] for d in docs}), key="doc-co")
        stand = f3.selectbox("Standing", ["All"] + sorted({d["standing"] for d in docs}), key="doc-st")
        shown = [d for d in docs if (not q or q.lower() in d["doc"].lower())
                 and comp in ("All", d["company"]) and stand in ("All", d["standing"])]
        st.dataframe([{"Document": d["doc"], "Company": d["company"], "Standing": d["standing"],
                       "Rank": d["rank"], "Figures": d["facts"], "Pages cited": d["pages_cited"],
                       "AI pages charged": d["pages_read"],
                       "Periods": ", ".join(d["periods"][:4]) + (" …" if len(d["periods"]) > 4 else "")}
                      for d in shown], use_container_width=True, hide_index=True,
                     column_config={"Rank": st.column_config.NumberColumn(
                         help="5 audited annual report · 4 interim · 3 presentation · 2 press release · "
                              "1 transcript. A higher rank wins a disagreement; equal ranks go to a person.")})
        if not shown:
            html('<div class="empty"><b>No document matches</b>Clear the search or filters.</div>')
            return
        section("Document detail")
        pick = st.selectbox("Open a document", [d["doc"] for d in shown], key="doc-pick",
                            label_visibility="collapsed")
        detail(next(d for d in shown if d["doc"] == pick))

    with tab_facts:
        facts = list(data.store().all())
        f1, f2, f3 = st.columns([1, 2, 1])
        who = f1.selectbox("Company", sorted({f.subject for f in facts}, key=data.name), format_func=data.name,
                           key="fx-co")
        q = f2.text_input("Search figures or quotes", placeholder="e.g. total_debt, CET1, sukuk", key="fx-q")
        periods = sorted({f.period for f in facts if f.subject == who})
        per = f3.selectbox("Period", ["All"] + periods, key="fx-per")
        shown = [f for f in facts if f.subject == who and (not q or q.lower() in (f.key + " " + f.quote).lower())
                 and per in ("All", f.period)]
        html(f'<div class="note">{len(shown):,} of {sum(f.subject == who for f in facts):,} figures for '
             f'{escape(data.name(who))}{" (first 500 shown)" if len(shown) > 500 else ""}.</div>')
        if shown:
            st.dataframe(_fact_rows(shown[:500]), use_container_width=True, hide_index=True)
        else:
            html('<div class="empty"><b>No figure matches</b>Missing is not zero: a figure that is not here has '
                 'not been read, and SANAD will refuse a question that needs it.</div>')


def _fact_rows(facts):
    return [{"Figure": f.key, "Value": str(f.value), "Unit": f.unit, "Period": f.period, "Document": f.doc,
             "Page": f.page, "Quote": " ".join(f.quote.split())[:140]} for f in facts]


def detail(d: dict) -> None:
    html(f'<div class="panel"><h4>{escape(d["doc"])}</h4><div class="kv" style="margin-top:8px">'
         f'<div class="k">Company</div><div>{escape(d["company"])}</div>'
         f'<div class="k">Standing</div><div>{escape(d["standing"])} (rank {d["rank"]} of 5)</div>'
         f'<div class="k">Figures taken</div><div>{d["facts"]} from {d["pages_cited"]} pages</div>'
         f'<div class="k">Periods</div><div>{escape(", ".join(d["periods"]))}</div>'
         f'<div class="k">Source file</div><div>Kept on the operator\'s machine only. Filings are the issuer\'s '
         f'copyright and are not redistributed; SANAD keeps the name, page and a short quote.</div></div></div>')
    facts = [f for f in data.store().all() if f.doc == d["doc"]]
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        section("Figures from this document")
        st.dataframe(_fact_rows(facts[:400]), use_container_width=True, hide_index=True, height=320)
    with c2:
        section("Runs that used it")
        used = data.runs_using(d["doc"])
        if not used:
            html('<div class="empty"><b>Not cited in a recorded run</b>Its figures are available to any analysis '
                 'that needs them.</div>')
        for r in list(reversed(used))[:6]:
            html(f'<div class="row"><div class="t">{escape(data.when(r["started"]))}</div><div class="b">'
                 f'{escape(r["goal"])}<small>{escape(r.get("outcome", ""))}</small></div></div>')
        section("Reading history")
        reads = [l for l in data.ledger() if l.get("note", "").startswith(d["doc"])]
        if not reads:
            html('<div class="note">No page of this document is in the budget ledger: it was read before the '
                 'ledger was introduced, or read without the model.</div>')
        for l in reads[-6:]:
            html(f'<div class="row"><div class="t">{escape(data.when(l["at"]))}</div><div class="b">'
                 f'{escape(l["note"])}<small>{l["pages"]} page charged</small></div></div>')
