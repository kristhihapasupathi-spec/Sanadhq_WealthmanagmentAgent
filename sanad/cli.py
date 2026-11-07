"""Command line: python -m sanad <command>"""

from __future__ import annotations

import argparse, json, sys
from decimal import Decimal

from pathlib import Path

DEFAULT_LEDGER = "data/evidence/page-budget.jsonl"

from sanad.skills import all_skills, by_team, coverage, get
from sanad.skills.registry import Status
from sanad.skills.runner import run_all, run_skill, verify


def _j(o):
    if isinstance(o, Decimal): return float(o)
    if hasattr(o, "__dict__"): return {k: v for k, v in vars(o).items() if not k.startswith("_")}
    return str(o)


def cmd_list(a):
    for team, group in by_team().items():
        work = sum(1 for s in group if s.status is Status.WORKING)
        print(f"\n{team.upper()}  ({work}/{len(group)} working)")
        for s in sorted(group, key=lambda s: (s.status.value, s.id)):
            flag = "*" if s.signature else " "
            mark = "OK  " if s.status is Status.WORKING else "--  "
            why = "" if s.status is Status.WORKING else f"  <- {s.blocker.value}"
            print(f"  {mark}{flag} [{s.priority}] {s.id:30}{why}")
    return 0


def cmd_run(a):
    r = run_skill(a.skill)
    print(f"{r.label}  {r.skill}")
    if r.blocked: print(f"  blocked: {r.blocked}"); return 1
    if not r.ok:  print(f"  error: {r.error}"); return 1
    print(json.dumps(r.value, default=_j, indent=2)[:4000])
    return 0


def cmd_verify(a):
    rep = verify()
    print(json.dumps(rep, indent=1))
    return 1 if rep["failures"] else 0


def cmd_coverage(a):
    c = coverage()
    print(f"Skills defined   : {c['defined']}")
    print(f"Working          : {c['working']}   ({c['working']/c['defined']*100:.0f}%)")
    print(f"Must-have working: {c['must_working']} of {c['must']}")
    print(f"Signature working: {c['signature_working']} of {c['signature']}")
    print("\nBy team:")
    for t, v in c["teams"].items():
        print(f"  {t:10} {v['working']:>2}/{v['defined']:<3} working"
              f"   {v['must_working']}/{v['must']} must-have")
    print("\nWhat blocks the rest:")
    for b, n in sorted(c["blockers"].items(), key=lambda kv: -kv[1]):
        print(f"  {n:>3}  {b}")
    if a.json:
        open(a.json, "w", encoding="utf-8").write(json.dumps(c, indent=1))
        print(f"\nwritten to {a.json}")
    return 0



def _parse_pages(spec, total):
    """'13,22' or '13-15' or '13,20-22' -> a sorted list of page numbers."""
    pages = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part.lstrip("-"):
            lo, _, hi = part.partition("-")
            pages.extend(range(int(lo), int(hi) + 1))
        else:
            pages.append(int(part))
    bad = [n for n in pages if n < 1 or n > total]
    if bad:
        raise ValueError(f"page(s) {', '.join(map(str, bad))} not in a {total}-page document")
    return sorted(set(pages))


def cmd_read(a):
    """Point the Filings Reader at a real filing."""
    from sanad.agents.pdfpages import read_pages

    path = Path(a.pdf)
    if not path.exists():
        print(f"no such filing: {path}")
        return 1
    try:
        pages = read_pages(path)
    except Exception as e:
        print(f"could not read {path.name}: {e}")
        return 1
    if a.pages:
        try:
            wanted = _parse_pages(a.pages, len(pages))
        except ValueError as e:
            print(f"bad --pages value {a.pages!r}: {e}")
            return 1
        pages = {n: pages[n] for n in wanted}

    if a.dry_run:
        print(f"{path.name}: would show the agent {len(pages)} page(s)")
        print()
        for n, text in sorted(pages.items()):
            head = " ".join(text.split())[:90]
            print(f"  page {n:>3}  {len(text):>6} chars  {head}")
        return 0

    from sanad.agents.budget import Budget
    from sanad.agents.filings import FilingsReader
    from sanad.agents.llm import ClaudeCli

    budget = None
    if not getattr(a, "no_budget", False):
        budget = Budget(limit=a.budget, path=a.ledger)
        try:
            spent, left = budget.spent(), budget.remaining()
        except ValueError as e:
            print(e)
            return 1
        wanted = len(pages)
        print(f"page budget: {spent} of {a.budget} already spent, {left} left")
        if left < 1:
            print(f"nothing left to spend. Raise --budget deliberately, or run "
                  f"`python -m sanad budget --limit {a.budget}` to see where it went.")
            return 1
        if wanted > left:
            # Read the first `left` pages rather than failing. Stopping at the
            # cap with facts in hand beats refusing and delivering nothing.
            keep = sorted(pages)[:left]
            print(f"this filing has {wanted} pages to read but only {left} are "
                  f"affordable: reading pages {keep[0]}-{keep[-1]} and stopping there.")
            pages = {n: pages[n] for n in keep}
        print()

    reader = FilingsReader(ClaudeCli(model=a.model, timeout=a.timeout), budget=budget)
    out = reader.read_pages(pages, doc=path.name)

    print(f"{path.name}")
    print(f"  pages read     {out.pages_read}")
    print(f"  model calls    {out.model_calls}  (self-corrections: {out.retries})")
    print(f"  facts verified {len(out.facts)}")
    print(f"  facts refused  {len(out.rejected)}")
    if out.rejection_rate is not None:
        print(f"  refusal rate   {out.rejection_rate:.0%}")
    if out.stopped_on_budget:
        print(f"  STOPPED        the page budget ran out mid-filing")
    if budget is not None:
        print(f"  budget left    {budget.remaining()} of {a.budget} pages")
    print()
    for f in sorted(out.facts, key=lambda f: (f.page, f.key)):
        note = f"   [{f.note}]" if f.note else ""
        print(f"  p{f.page:<4}{f.key:38} {f.value:>12} {f.unit:<8} {f.period:<14} {f.quote[:50]!r}{note}")
    for r in out.rejected:
        print(f"  REFUSED p{r.page} {r.key}: {r.reason[:150]}")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        payload = [
            dict(key=f.key, value=str(f.value), unit=f.unit, period=f.period,
                 doc=f.doc, page=f.page, quote=f.quote, agent=f.agent, note=f.note)
            for f in out.facts
        ]
        Path(a.out).write_text(json.dumps(payload, indent=1), encoding="utf-8")
        print()
        print(f"  {len(payload)} verified facts written to {a.out}")
    return 0


def cmd_analyse(a):
    """Answer a question from cited evidence, through the calculator."""
    from sanad.agents.analyst import Analyst, MissingEvidence
    from sanad.agents.coordinator import publish_gate
    from sanad.agents.store import SqliteEvidenceStore

    store = SqliteEvidenceStore(a.db)
    if store.count() == 0:
        print(f"{a.db} is empty. Run `python -m sanad ingest` first.")
        return 1

    analyst = Analyst(store, subject=a.subject)
    try:
        spread = analyst.leverage_across_bases(
            debt_period=a.debt_period,
            ebitda_period=a.ebitda_period,
            reported_key=a.reported_key,
        )
    except MissingEvidence as e:
        print(e)
        return 1

    print(f"{a.subject.upper()} -- net debt to EBITDA, on each defensible basis")
    print()
    for name, f in spread.items():
        print(f"  {f.label:22} {f.value:>7}x   {f.basis}")
    print()

    headline = spread["as_debt"]
    if headline.reported is not None:
        verdict = "agrees with" if headline.agrees else "DISAGREES with"
        print(f"  recomputed {headline.value}x {verdict} the "
              f"{headline.reported}x the company publishes")
        print()

    print("  every figure, with the page a reader can check:")
    for c in headline.inputs:
        quote = " ".join(c.quote.split())[:56]
        print(f"    {c.key[:36]:36} {str(c.value):>9} {c.unit:<8} "
              f"p{c.page:<4} \"{quote}\"")
    print()

    low = min(f.value for f in spread.values())
    high = max(f.value for f in spread.values())
    if low:
        print(f"  the finding: the treatment of the hybrid notes moves this from "
              f"{low}x to {high}x")
        print(f"  ({high / low:.1f} times), on a choice the company discloses but "
              f"the headline does not.")
        print()

    claim = headline.sentence()
    gate = publish_gate(claim, store, subject=a.subject,
                        derived=headline.derived_values)
    print(f"  publish gate: {'ALLOWED' if gate.allowed else 'BLOCKED'}")
    for r in gate.reasons:
        print(f"    - {r[:150]}")
    print()
    print(f"  {claim}")
    return 0


def cmd_ingest(a):
    """Load run output into the durable store, re-checking every citation."""
    import glob

    from sanad.agents.ingest import (
        load_evidence,
        pages_from_directory,
        subject_from_directory,
    )
    from sanad.agents.store import SqliteEvidenceStore

    files = sorted(glob.glob(a.pattern))
    if not files:
        print(f"nothing matched {a.pattern!r}")
        return 1

    store = SqliteEvidenceStore(a.db)
    pages_for = pages_from_directory(a.filings)
    subject_for = subject_from_directory(a.filings)

    refused = []
    for f in files:
        try:
            out = load_evidence(f, store, pages_for=pages_for,
                                subject_for=subject_for)
        except ValueError as e:
            print(f"{Path(f).name}: {e}")
            continue
        print(f"  {out.source:34} read {out.read:5}  stored {out.stored:5}  "
              f"held {out.already_held:4}  refused {len(out.refused):4}")
        refused += out.refused

    print()
    print(f"store {a.db} holds {store.count()} facts "
          f"on {len(store.subjects())} (company, figure, period) subjects")
    print(f"citations re-checked against the PDFs; {len(refused)} refused")
    for r in refused[: a.show]:
        print(f"   - {r[:160]}")
    return 0


def cmd_conflicts(a):
    """Report where the evidence genuinely disagrees, and how it routes."""
    from sanad.agents.coordinator import authority, route_challenge
    from sanad.agents.store import SqliteEvidenceStore

    store = SqliteEvidenceStore(a.db)
    if store.count() == 0:
        print(f"{a.db} is empty. Run `python -m sanad ingest` first.")
        return 1

    conflicts = store.conflicts()
    print(f"{store.count()} facts on {len(store.subjects())} subjects")
    print(f"genuine disagreements: {len(conflicts)}")
    print()
    if not conflicts:
        print("Nothing to escalate. Figures printed at different precision in")
        print("different documents are reconciled, not reported as conflicts:")
        print("a detector that cries wolf gets switched off.")
        return 0

    for c in conflicts:
        print("-" * 72)
        print(f"{c.subject.upper()}  {c.key}  ({c.period})")
        for f in c.facts:
            print(f"   {str(f.value):>14} {f.unit:<9} "
                  f"{authority(f.doc).name:<14} {f.doc} p{f.page}")
        r = route_challenge(c)
        print(f"   rule      : {r.rule}")
        print(f"   escalated : {r.escalated}")
        if r.winner is not None:
            print(f"   winner    : {r.winner.value} {r.winner.unit} "
                  f"({r.winner.doc} p{r.winner.page})")
        print(f"   reason    : {r.reason}")
        print()
    return 0


def cmd_scout(a):
    """Rank the pages of a filing without calling a model. Costs nothing."""
    import glob
    from sanad.agents.pdfpages import read_pages
    from sanad.agents.scout import plan_investigation

    targets = sorted(glob.glob(a.pdf)) if ("*" in a.pdf or "?" in a.pdf) else [a.pdf]
    if not targets:
        print(f"nothing matched {a.pdf!r}")
        return 1

    total = 0
    for target in targets:
        path = Path(target)
        try:
            pages = read_pages(path)
        except Exception as e:
            print(f"{path.name}: could not read ({e})")
            continue
        plan = plan_investigation(pages, budget=a.budget)
        total += plan.spend
        print(f"{path.name}")
        print(f"  {len(pages)} pages, {plan.considered - plan.skipped} worth reading, "
              f"planning {plan.spend}")
        for why in plan.reasons[: a.show]:
            terms = ", ".join(why.terms[:6])
            more = f" +{len(why.terms) - 6}" if len(why.terms) > 6 else ""
            print(f"    p{why.page:<4} score {why.score:>4}  {why.figures:>3} figures  "
                  f"{terms}{more}")
        if plan.spend > a.show:
            print(f"    ... and {plan.spend - a.show} more")
        print()

    if len(targets) > 1:
        print(f"total planned: {total} page(s) across {len(targets)} document(s)")
    return 0


def cmd_budget(a):
    """Show where the page quota went."""
    from sanad.agents.budget import Budget

    b = Budget(limit=a.limit, path=a.ledger)
    try:
        entries = b.ledger()
    except ValueError as e:
        print(e)
        return 1

    print(f"page budget  {b.summary()}")
    print(f"ledger       {b.path}")
    if not entries:
        print()
        print("nothing spent yet.")
        return 0

    print()
    running = 0
    for c in entries:
        running += c.pages
        print(f"  {c.at}  {c.pages:>3} page(s)  (running {running:>4})  {c.note}")
    return 0


def cmd_org(a):
    """Print the reporting structure, with what backs each authority.

    The point of printing it rather than drawing it: every line here is read
    out of `sanad.org`, which the tests hold against the skill registry. A
    chart in a slide can be out of date. This cannot be.
    """
    from sanad import org

    if a.json:
        print(_j({
            "people": [{"id": p.id, "title": p.title, "level": p.level.value,
                        "reports_to": p.reports_to,
                        "authorities": [x.value for x in p.authorities],
                        "mechanisms": list(p.mechanisms), "remit": p.remit}
                       for p in org.people()],
            "departments": [{"id": d.id, "name": d.name, "manager": d.manager,
                             "chain": org.chain_of_command(d.id),
                             "remit": d.remit} for d in org.departments()],
        }))
        return

    from sanad.skills.registry import by_team
    counts = {t: (sum(1 for s in g if s.run is not None), len(g))
              for t, g in by_team().items()}

    def line(pid, depth):
        p = org.person(pid)
        pad = "    " * depth
        print(f"{pad}{p.title}")
        for aut in p.authorities:
            print(f"{pad}  authority : {aut.value}")
        for m in p.mechanisms:
            print(f"{pad}  backed by : {m}")
        for d in org.departments():
            if d.manager == pid:
                w, n = counts.get(d.id, (0, 0))
                print(f"{pad}    [{d.name}]  {w}/{n} skills working")
        for q in org.people():
            if q.reports_to == pid:
                line(q.id, depth + 1)

    head = [p for p in org.people() if p.reports_to is None][0]
    print()
    line(head.id, 0)
    print()
    gate = org.person(org.holder_of(org.Authority.PUBLISH_GATE))
    budget = org.person(org.holder_of(org.Authority.ALLOCATION))
    print(f"Separation of duties: {gate.title} does not report to "
          f"{budget.title},")
    print("so the veto cannot be overruled by the officer whose output it "
          "blocks.")
    print("A dispute between two desks of one officer stops at that officer:")
    for a_, b_ in (("wealth", "tokenization"), ("wealth", "quality")):
        who = org.person(org.escalates_to(a_, b_))
        print(f"  {a_} vs {b_:13} -> {who.title}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="sanad")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("skills").set_defaults(func=cmd_list)
    r = sub.add_parser("run"); r.add_argument("skill"); r.set_defaults(func=cmd_run)
    sub.add_parser("verify").set_defaults(func=cmd_verify)
    og = sub.add_parser("org", help="who reports to whom, and what backs it")
    og.add_argument("--json", action="store_true"); og.set_defaults(func=cmd_org)
    c = sub.add_parser("coverage"); c.add_argument("--json"); c.set_defaults(func=cmd_coverage)
    rd = sub.add_parser("read", help="run the Filings Reader agent over a filing")
    rd.add_argument("pdf")
    rd.add_argument("--pages", help="e.g. 13,22 or 13-15")
    rd.add_argument("--model", default="claude-opus-5-5")
    rd.add_argument("--timeout", type=int, default=280)
    rd.add_argument("--out", help="write the verified facts to this JSON file")
    rd.add_argument("--dry-run", action="store_true",
                    help="show what the agent would read, without calling a model")
    rd.add_argument("--budget", type=int, default=100,
                    help="hard cap on model calls, cumulative across every run "
                         "(default 100). One call per page.")
    rd.add_argument("--ledger", default=str(DEFAULT_LEDGER),
                    help="where the cumulative spend is recorded")
    rd.add_argument("--no-budget", action="store_true",
                    help="run with no cap. Spends quota until the plan refuses.")
    rd.set_defaults(func=cmd_read)

    an = sub.add_parser("analyse", help="answer a question from cited evidence")
    an.add_argument("subject", nargs="?", default="aldar")
    an.add_argument("--db", default="data/evidence/sanad.db")
    an.add_argument("--debt-period", default="AT-2025-12-31")
    an.add_argument("--ebitda-period", default="FY2025")
    an.add_argument("--reported-key", default="net_debt_to_adj_ebitda",
                    help="the company's own published ratio, to check against")
    an.set_defaults(func=cmd_analyse)

    ig = sub.add_parser("ingest", help="load run output into the durable store")
    ig.add_argument("pattern", nargs="?", default="data/evidence/*.json",
                    help="which run files to load")
    ig.add_argument("--db", default="data/evidence/sanad.db")
    ig.add_argument("--filings", default="data/filings",
                    help="where the PDFs live, for re-checking citations")
    ig.add_argument("--show", type=int, default=8,
                    help="how many refusals to print")
    ig.set_defaults(func=cmd_ingest)

    cf = sub.add_parser("conflicts", help="where the evidence disagrees")
    cf.add_argument("--db", default="data/evidence/sanad.db")
    cf.set_defaults(func=cmd_conflicts)

    sc = sub.add_parser("scout", help="rank a filing's pages without spending quota")
    sc.add_argument("pdf", help="a path, or a glob like 'data/filings/*/*.pdf'")
    sc.add_argument("--budget", type=int, default=25,
                    help="how many pages to plan per document (default 25)")
    sc.add_argument("--show", type=int, default=12,
                    help="how many planned pages to print per document")
    sc.set_defaults(func=cmd_scout)

    bg = sub.add_parser("budget", help="show where the page quota went")
    bg.add_argument("--limit", type=int, default=100)
    bg.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    bg.set_defaults(func=cmd_budget)
    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
