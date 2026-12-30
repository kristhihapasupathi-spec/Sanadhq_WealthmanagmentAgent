"""Documents: every filing read, its standing, and every figure taken from it."""

from __future__ import annotations

from html import escape

import streamlit as st

from ui import data
from ui.components import header, html, metric, section, table


def render() -> None:
    header("Documents", "Every filing SANAD has read, and every figure taken from it with its page and quote.")
    docs = data.documents()
    if not docs:
        html('<div class="empty"><b>No documents have been read</b>The evidence store is empty on this machine.</div>')
        return
    html(f'<div class="note" style="margin:-14px 0 18px">{len(docs)} filings · '
         f'{len({d["subject"] for d in docs})} companies · {sum(d["facts"] for d in docs):,} cited figures</div>')

    tab_docs, tab_facts, tab_same = st.tabs(["Library", "Figure search", "Similar documents and figures"])
    with tab_docs:
        f1, f2, f3 = st.columns([2, 1, 1])
        q = f1.text_input("Search documents", placeholder="File name", key="doc-q")
        comp = f2.selectbox("Company", ["All"] + sorted({d["company"] for d in docs}), key="doc-co")
        stand = f3.selectbox("Standing", ["All"] + sorted({d["standing"] for d in docs}), key="doc-st")
        shown = [d for d in docs if (not q or q.lower() in d["doc"].lower())
                 and comp in ("All", d["company"]) and stand in ("All", d["standing"])]
        table([{"Company": d["company"], "Document": d["doc"], "Type": d["standing"],
                       "Figures": d["facts"]} for d in shown], use_container_width=True, hide_index=True,
                     column_config={"Type": st.column_config.TextColumn(
                         help="Audited annual reports outrank interim statements, then presentations, press "
                              "releases and call transcripts. Equal types that disagree go to a person.")})
        if not shown:
            html('<div class="empty"><b>No document matches</b>Clear the search or filters.</div>')
            return
        section("Open a document")
        pick = st.selectbox("Open a document", [d["doc"] for d in shown], key="doc-pick",
                            label_visibility="collapsed")
        detail(next(d for d in shown if d["doc"] == pick))

    with tab_same:
        _similar(docs)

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
            table(_fact_rows(shown[:500]), use_container_width=True, hide_index=True)
        else:
            html('<div class="empty"><b>No figure matches</b>Missing is not zero: a figure that is not here has '
                 'not been read, and SANAD will refuse a question that needs it.</div>')


def _fact_rows(facts):
    return data.fact_rows(facts)


def _similar(docs) -> None:
    from sanad.filings_view import period_words, similar_documents, similar_figures
    facts, index = list(data.store().all()), data.page_index()
    who = st.selectbox("Company", sorted({f.subject for f in facts}, key=data.name), format_func=data.name,
                       key="sim-co")
    mine = [f for f in facts if f.subject == who]
    section("Documents that look alike", "compared on what was read from them, never on the file name alone")
    pairs = similar_documents(mine, index)
    if not pairs:
        html('<div class="note">Only one document of each kind has been read for this company.</div>')
    for c in pairs:
        html('<div class="card" style="margin-bottom:.7rem"><b>' + " · ".join(escape(d) for d in c.documents)
             + '</b><ul style="margin:.4rem 0 0 1.1rem">' + "".join(f"<li>{escape(l)}</li>" for l in c.explanation)
             + '</ul></div>')
    section("Figures that sound alike and differ", "what each one is, and what the filing shows about why")
    sims = similar_figures(mine, index)
    if not sims:
        html('<div class="note">No two figures of the same kind differ in one period for this company.</div>')
        return
    periods = sorted({c.period for c in sims})
    per = st.selectbox("Period", periods, index=len(periods) - 1, key="sim-per",
                       format_func=period_words)
    for c in [c for c in sims if c.period == per]:
        with st.container(border=True):
            table([{"Figure": d.figure[:1].upper() + d.figure[1:], "Value": d.value, "Statement": d.statement,
                    "Where": d.where()} for d in c.figures])
            html('<ul class="note" style="margin:.3rem 0 0 1.1rem">' + "".join(f"<li>{escape(r)}</li>" for r in c.reasons)
                 + '</ul>')


def detail(d: dict) -> None:
    html(f'<div class="card"><h4>{escape(d["doc"])}</h4><div class="kv" style="margin-top:8px">'
         f'<div class="k">Company</div><div>{escape(d["company"])}</div>'
         f'<div class="k">Standing</div><div>{escape(d["standing"])} (rank {d["rank"]} of 5)</div>'
         f'<div class="k">Figures taken</div><div>{d["facts"]} from {d["pages_cited"]} pages</div>'
         f'<div class="k">Periods</div><div>{escape(", ".join(d["periods"]))}</div>'
         f'<div class="k">Source file</div><div>Kept on the operator\'s machine only. Filings are the issuer\'s '
         f'copyright and are not redistributed; SANAD keeps the name, page and a short quote.</div></div></div>')
    facts = [f for f in data.store().all() if f.doc == d["doc"]]
    from sanad.filings_view import page_summary
    index = data.page_index()
    meta = index.get(d["doc"], {})
    if meta:
        html(f'<div class="note" style="margin:.6rem 0">{escape(meta.get("language", ""))} · '
             f'{meta.get("pages_in_file", "?")} pages in the file · {len(meta.get("pages", {}))} pages cited</div>')
    section("What each cited page contains", "PDF page and the page number printed in the report")
    html('<div class="list">' + "".join(
        f'<div class="row"><div class="b" style="font-size:.93rem">{escape(page_summary(d["doc"], p, facts, index))}</div></div>'
        for p in sorted({int(f.page) for f in facts})) + '</div>')
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        section("Figures from this document")
        table(_fact_rows(facts[:400]), use_container_width=True, hide_index=True, height=320)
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
