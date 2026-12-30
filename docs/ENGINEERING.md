> **Engineering log.** Written as SANAD was built; test counts and coverage in older sections are as they were at the time. Current figures are in `TESTING.md`.

# SANAD — calculator engine + agent layer

The deterministic half of SANAD. **No language model touches these numbers.** Agents read
filings and produce structured records; this code does the arithmetic, so every figure is
reproducible and testable.

## Setup

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install pytest
.venv/Scripts/python.exe -m pip install pypdf
.venv/Scripts/python.exe -m pytest -q          # 546 tests
.venv/Scripts/python.exe demo_refinancing_wall.py
```

## What is implemented

Nineteen of the twenty-two signature skills from the catalogue, and 52 of 92 overall:

| Module | Skills |
|---|---|
| `sanad/calc/money.py` | Decimal money, unit normalisation, basis points, `safe_div` |
| `sanad/calc/debt.py` | `maturity-wall` · `lease-liability-analysis` · `rate-stress-test` · `covenant-headroom` · `bank-funding-metrics` · `at1-perpetual-flag` |
| `sanad/calc/portfolio.py` | `portfolio-debt-wall` ⭐ · `fund-look-through` ⭐ · `hidden-concentration-check` ⭐ |
| `sanad/calc/sharia.py` | `sharia-multi-method` ⭐ · `lease-sensitivity` · `threshold-early-warning` · `purification-calc` |
| `sanad/calc/valuation.py` | `ifrs16-consistency-check` ⭐ · `ev-ebitda-peers` · `uae-cost-of-capital` · `bank-valuation` |

## Design rules these enforce

**Decimal, never float.** A rounding error in a debt schedule is a wrong answer, not a
cosmetic problem.

**Missing is not zero.** `safe_div` returns `None` when a denominator is missing, and a
ratio with no denominator is reported as unknown. A Sharia screen with no market cap
returns `UNKNOWN`, never `PASS`.

**Both lease bases, always.** `net_debt` reports with and without leases, and every
downstream ratio records which basis it used.

**The IFRS 16 check raises, it does not warn.** A warning gets ignored. Pairing
post-IFRS 16 EBITDA with an enterprise value that excludes lease liabilities raises
`ConsistencyError` and blocks publication. The demo shows the error costs 5.5% on the
multiple — enough to change a recommendation.

**Perpetuals are not dated debt.** An AT1 sukuk whose payments can be cancelled is
reported separately, not bucketed in the maturity wall and not counted in net debt.
Treating it as ordinary debt overstates the near-term wall.

**Sharia thresholds are configuration, not rulings.** Methodologies carry a `source`
field, and every default is marked `UNVERIFIED` because research found sources citing
both 30% and 33% for the same family. Replace them with each methodology's published
document, and have a qualified reviewer confirm the parameters before relying on a
verdict. Borderline cases return `REVIEW`, not a decision.

**Portfolio coverage is stated.** `portfolio_debt_wall` reports what share of the
portfolio it actually had debt data for. An aggregate built on 60% of a portfolio is not
presented as the whole.

## What the demo shows

`demo_refinancing_wall.py` runs the flagship scenario through the real calculator.
Findings from that run:

- Developer A's cover holds at +200bp (2.07x) and breaks at +300bp (1.86x).
- The Sharia verdict is **lease-sensitive**: it passes the market-cap basis without
  leases with only 0.5pp of headroom, and fails once leases count. Two methodologies
  disagree, so the method chosen decides the answer.
- Fatima holds Developer A at 35.5% against a 30% limit — but only 31% directly. The
  breach is **hidden**: the rest arrives through her UAE equity ETF.

Every figure in the demo is invented. No real filing has been read yet.

## The agent layer

`sanad/agents/` is the half a model touches. It reads filings; it never computes.

| Module | What it does |
|---|---|
| `sanad/agents/llm.py` | The single seam to a model. `ClaudeCli` runs headless Claude Code on an existing subscription rather than a metered key; `FakeModel` drives whole agents in tests with no network. Tools are switched off: the model reads text and returns text. |
| `sanad/agents/pdfpages.py` | Filing text kept attached to its page number. Deliberately dumb — no cleaning, no reflowing — so a verified quote can be found by a human opening that page. |
| `sanad/agents/evidence.py` | The boundary. A fact enters only with a document, a page and the sentence it was read from, and the quote is checked against the extracted text of that page. |
| `sanad/agents/filings.py` | The Filings Reader agent: the loop. Page in, checked facts out, plus an honest list of what was refused. |
| `sanad/agents/store.py` | The same store, on disk. Facts outlive the run, re-reading a page does not duplicate anything, and history is kept rather than overwritten — without which restatement tracking is impossible. |
| `sanad/agents/coordinator.py` | What happens when two agents disagree, the gate that stops a claim leaving the system, and the rule for when to stop reading. |
| `sanad/agents/scout.py` | Which pages are worth the quota. Deterministic text matching, so planning never consumes the budget it is planning. |
| `sanad/agents/budget.py` | A hard, cumulative cap on model calls, with the ledger on disk. |
| `sanad/agents/ingest.py` | Moving a run's output into the durable store, re-checking every citation against the PDF rather than trusting the file. |
| `sanad/agents/analyst.py` | The join. Cited evidence in, `fin.calc` does the arithmetic, an answer out carrying the page of every figure beneath it. |

### The citation check

An agent may not put a figure in the evidence store without quoting the sentence it
read it from. The quote is searched for on the page cited, ignoring the whitespace
PDF extraction scatters through a line. If it is not there, the fact is refused and
never reaches the calculator.

The page number is assigned by the code, not reported by the model, so a citation
cannot be invented — only a quote can, and a quote is checked.

### Self-correction

The first real run against page 13 came back in the model's own schema with no
quotes at all, and every entry was refused. The reader now tells the model exactly
what it refused and asks once more; the retry is counted and reported, because a
system that hides its retries is not auditable.

## The page budget

The engine is headless Claude Code on a human's existing plan. There is no
metered key, so an overrun does not produce a surprise invoice -- it produces
a rate limit, which is worse at a demo. Either way the cost is real and it is
somebody's.

```bash
.venv/Scripts/python.exe -m sanad read <pdf> --pages 13,22 --budget 100
.venv/Scripts/python.exe -m sanad budget --limit 100     # where the quota went
```

Two decisions make this a cap rather than a comment:

**The ledger is on disk and the cap is cumulative.** A counter that resets each
process is not a cap -- the fifth run spends the same hundred pages again.

**It fails closed.** A damaged ledger raises rather than reporting zero spent,
because reporting zero would hand the whole budget out a second time.

Running out mid-document is normal, not exceptional: a 258-page annual report
exhausts any sane cap. So the reader stops cleanly and keeps every fact the
quota already paid for, rather than raising and discarding work already bought.

## Choosing what to read, before paying to read it

One model call per page, against six hundred pages of filings, means *which*
pages get read matters more than how well they get read. If the thing choosing
were itself a model, planning would consume the budget it was planning.

So the Scout is text matching: free, instant over every page of every document,
and wrong in predictable ways a human can correct. It does not claim to
understand a page. It ranks pages and states its reasons.

```bash
.venv/Scripts/python.exe -m sanad scout "data/filings/*/*.pdf" --budget 8
```

```
aldar-annual-report-2023-full.pdf
  258 pages, 8 worth reading, planning 8
    p217  score   98   38 figures  borrowings, lease liabilit, term loan,
                                   revolving credit, covenant, finance cost
    p219  score   85   25 figures  total debt, borrowings, maturity profile,
                                   fixed rate, floating rate, hedg
dib-annual-report-2025.pdf
    p179  score   70   52 figures  sukuk, perpetual, tier 1
```

Two rules keep the ranking from being noise. **Terms and figures must both be
present** -- a page of numbers with no financial vocabulary is a contents
listing, and vocabulary with no numbers is the narrative section. **An unspent
budget is not a failure**: when three pages are worth reading, the plan is
three pages.

## What has actually been read

```bash
.venv/Scripts/python.exe -m sanad scout "data/filings/*/*.pdf"   # free
.venv/Scripts/python.exe -m sanad read   <pdf> --pages 13,22 --budget 100
.venv/Scripts/python.exe -m sanad ingest                          # into the store
.venv/Scripts/python.exe -m sanad conflicts
```

Three UAE issuers, eight documents, 629 pages on disk: Aldar Properties (the
FY2025 results presentation, the earnings call transcript, the Q4 press release
and the 258-page audited 2023 annual report), Dubai Islamic Bank (the 205-page
audited 2025 annual report and the Q2 2025 deck) and Emirates NBD (the FY2025
investor presentation).

The Scout chose 35 pages out of those 629. The live run over them produced
**1,218 verified facts and one refusal**, each carrying a quote checked against
its page — then re-checked a second time, independently, when loaded into the
store:

```
store data/evidence/sanad.db holds 1218 facts on 1154 (company, figure, period) subjects
citations re-checked against the PDFs; 0 refused
```

35 of a 100-page budget spent. One model call per page, no retries needed.

What the agents found that matters to the arithmetic:

- Gross debt of **AED 25,187mn** at 31 Dec 2025 — and the footnote that it
  **includes AED 5.5bn of subordinated hybrid notes**.
- Net debt to EBITDA of **1.0x** and EBITDA to interest of **7.6x**, both
  carrying Aldar's own caveat that they **exclude IFRS 16 lease liabilities**.
- An average debt maturity of **5.0 years** that **excludes the hybrid notes**.
- DIB's perpetual sukuk and Tier 1 instruments, read from the audited note.

Those caveats are two of this repo's design rules — perpetuals are not dated
debt, and both lease bases always — showing up unprompted in a real filing.
Aldar excludes the hybrids from its own leverage ratios. A maturity wall that
buckets them would overstate the near-term wall by AED 5.5bn.

## Four bugs the live run found

Running against real filings cost 35 pages of quota and exposed four defects
that no fixture had. All four were in the parts of this README that boasted
the loudest. Three are below; the fourth, in the publish gate, is described
under **The join** because that is where it surfaced.

### A model doing arithmetic

The first live page read `202,907` from a table headed **AED '000** and
reported `202.907 AED_MN`. The arithmetic was right, which is not the point:
the rule is that no language model touches these numbers, and dividing by a
thousand is touching them.

The cause was not the model. The system prompt already said *never calculate,
infer, convert or estimate* — and the schema offered `AED_BN|AED_MN|AED` and
nothing for thousands. A model reading an audited statement, which is almost
always printed in thousands, had no honest option available.

**An instruction cannot forbid what the schema makes unavoidable.** `AED_000`
is now a unit the store understands and the schema offers. The same page
re-read reports `202907 AED_000`.

### A store with no notion of which company

Put 1,193 facts from three issuers in one store, ask for disagreements, and the
first one offered was DIB's CET1 ratio of 12.3% against Emirates NBD's 14.4%.

They are different banks. `Fact` had no subject, so every issuer was one
entity. It now carries one, taken from the folder the filing sits in — which
company a document belongs to is a filing-system fact, not a judgement, so no
model is involved in deciding it.

### A conflict detector that could not see rounding

Aldar's results presentation prints gross profit of **11,575 AED mn**. Its own
press release prints **11.6 AED bn**. Normalised to base units those differ by
25 million, so the detector called it a contradiction — and did the same for
fifteen other pairs.

It is a press release rounding to one decimal. **A figure printed to one
decimal in billions does not assert a point, it asserts a range**, and 11,575
is inside the range 11.6 asserts. Agreement is now overlap of what each page
asserts, derived from the printed decimal places, so it is a property of how
the page was written rather than a tolerance someone picked.

```
11.6  AED_BN  asserts  [11,550,000,000 .. 11,650,000,000]
11575 AED_MN  asserts  [11,574,500,000 .. 11,575,500,000]   -> they overlap
```

The same rule fixed a third defect in the publish gate, which matched figures
on exact equality and so would have **blocked a true claim** phrased "AED 11.6
billion" against evidence of 11,575 AED mn. It still bites the other way:
evidence rounded to 11.6bn does not license asserting 11,512,000,000.

All sixteen real pairs are locked in as regression tests. If a later change
splits any of them, the test names which pair broke.

### What the detector says now

```
$ python -m sanad conflicts
1218 facts on 1154 subjects
genuine disagreements: 0

Nothing to escalate. Figures printed at different precision in different
documents are reconciled, not reported as conflicts.
```

Zero is the honest answer, and it is a result rather than an absence: sixteen
figure pairs appear in two documents at different precision across these three
issuers, and all sixteen are reconciled instead of raised. The coarsest is
21,397 AED mn printed as "21 AED bn" — 1.9% apart, and correct.

It also means **the Coordinator's authority ranking has no real conflict to
resolve in this evidence**, so `route-challenge` still demonstrates against a
clearly labelled illustrative second source. Well-run issuers agreeing with
themselves is not a failure of the detector; it does mean the demo is a fixture
until a genuine restatement turns up.

## The join: a cited claim, end to end

For most of this project the two halves did not touch. Agents verified facts
into a store; `fin.calc` did arithmetic on invented fixtures. `sanad analyse` is
the bridge.

```bash
.venv/Scripts/python.exe -m sanad analyse aldar
```

```
ALDAR -- net debt to EBITDA, on each defensible basis

  accounting basis       0.98x   hybrid notes counted in full as debt
  rating-agency basis    0.74x   half the hybrid treated as equity
  subordinated basis     0.49x   hybrid excluded from debt entirely

  recomputed 0.98x agrees with the 1.0x the company publishes

  every figure, with the page a reader can check:
    total_debt                     25187 AED_MN  p13  "Debt1 25,187 16,386"
    outstanding_subordinated_...     5.5 AED_BN  p13  "Subordinated Hybrid Notes 5.5"
    free_unrestricted_cash          14.2 AED_BN  p13  "cash 3 14.2"
    ebitda                          11.2 AED_BN   p5  "EBITDA 2.4 11.2 36%"
    net_debt_to_adj_ebitda           1.0 TIMES   p13  "Net Debt to Adj. EBITDA 1.0x"

  publish gate: ALLOWED
```

Two things in that output are worth more than the rest.

**The recomputation agrees with the company.** SANAD derived 0.98x from four
separately cited figures and Aldar publishes 1.0x on page 13. Nothing was
calibrated to make that happen; the agreement is the check working.

**The answer has three values, and says so.** Aldar's own disclosure is that
its AED 5.5bn of subordinated hybrid notes are **100% debt for accounting**
and carry **50% equity credit with the rating agencies** — both on the record,
the second from page 19 of the earnings call. So leverage is 0.98x to a
creditor, 0.74x to an agency and 0.49x on the basis Aldar itself uses for its
average-maturity figure.

The ratio doubles on a choice the company discloses and the headline does not.
A ratio quoted without its basis is not a number, it is a rumour — which is
why the basis is part of the answer rather than a footnote.

### Three rules the bridge enforces

**It may not invent an input.** A missing figure raises, naming every gap at
once rather than one per attempt. Substituting zero would turn absent evidence
into a confident answer, which is the most dangerous thing this system could
do. "Missing is not zero" already held inside the calculator; the boundary is
where it would have leaked.

**It does no arithmetic of its own.** Every number comes out of `fin.calc`.
The money answer and the ratio share one net-debt implementation, so they
cannot disagree.

**A derived figure travels with its provenance.** No filing prints this ratio,
so the publish gate blocked the correct claim along with a tampered one — it
could not tell *nobody read this* from *this system worked it out from figures
somebody read*. A declared derivation passes; an undeclared figure does not,
and declaring one does not license another:

```
"net debt to EBITDA is 0.98x"                        -> ALLOWED (derived, declared)
"net debt to EBITDA is 0.98x, free cash 17.9 bn"     -> BLOCKED (17.9 unread)
```

### A fourth bug, found the same way

Widening comparison to allow for rounding opened a hole in the other
direction. Among 1,218 facts are figures printed to one significant digit —
"18 AED bn" asserts anything from 17.5 to 18.5bn — so overlap alone let a
claim of "17.9 AED bn" through although nobody read 17.9. On the real store
that **accepted a deliberately altered figure**.

The rule that closes it is containment: the evidence's range must sit *inside*
the claim's. You may round 11,575 to "11.6 billion"; you may not turn "18
billion" into 17.9. The gate also now takes the company being discussed, so
Emirates NBD's figures cannot vouch for a claim about Aldar.

## When two agents disagree

A multi-agent system is only worth building if it handles disagreement by a stated
rule rather than by whichever agent happened to run last.

**The rule is the one an analyst uses.** Audited statements outrank management
presentations; a presentation outranks a press release; a press release outranks
what someone said aloud on an earnings call. Where two documents of equal standing
disagree, the Coordinator escalates instead of guessing, and says what the human
has to decide.

```
python -m sanad run route-challenge
  rule      : document authority
  winner    : 25500 AED_MN (debt-detective)
  set_aside : 25187 AED_MN (filings-reader)
  reason    : total_debt (FY2025) resolved to 25500 AED_MN: the annual report
              (page 220) is an audited annual report and outranks 25187 AED_MN
              from aldar-fy2025-results-presentation.pdf (page 13).
```

The losing figure is kept, not deleted. A resolution nobody can audit is not a
resolution.

**The conflict detector is unit-aware.** One agent reading 11.1 on a chart labelled
AED bn and another reading 11,100 in a table labelled AED mn are *agreeing*. A
detector that flags that cries wolf on every filing, and one that cries wolf gets
switched off.

## The publish gate

A claim leaves the system only if every figure in it was read from a filing and
nothing it rests on is still disputed. The gate **blocks**; it does not warn,
because a warning gets ignored.

```
python -m sanad run publish-gate
  published : Gross debt stands at 25,187 AED mn (page 13).
  blocked   : Gross debt stands at 25,187 AED mn and lease liabilities add 4,100.
  why       : the figure 4100 appears in the claim but is not in evidence:
              no agent read it from a filing
```

It ignores page references, years and dates, so the flags mean something.

Derived figures are marked as derived. Net debt is not printed anywhere on Aldar's
page 13; deriving it from debt and cash is legitimate, presenting the result as
something the filing said is not:

```
python -m sanad run recompute-metric
  recomputed_aed    : 3852000000
  derived_not_quoted: true
  reported_in_filing: null
  detail            : net_debt (FY2025) derived from total_debt ... page 13;
                      cash ... page 13
```

## Not done

- **The join covers one question, not the catalogue.** `sanad analyse` takes
  leverage from cited evidence through `fin.calc` and out as a claim naming its
  pages. The maturity wall, the Sharia screen and the portfolio skills still
  run on invented fixtures; each needs the same treatment.
- **`assign-task` is still unbuilt**, so nothing hands work to a *named* agent.
  The Scout plans, the reader reads and the Coordinator decides when to stop,
  but there is no roster. The Forecast team remains empty (0/6).
- **The Coordinator has no real conflict to resolve.** Its authority ranking
  works and is tested, but these three issuers agree with themselves, so
  `route-challenge` demonstrates against a labelled illustrative source. A
  genuine restatement would make it real; none is in the evidence yet.

- **Two documents could not be fetched.** Emaar's results presentation and
  Emirates NBD's bilingual financial statements sit behind Cloudflare. No bot
  check was circumvented; those two need downloading by hand. The Arabic
  cross-check (`bilingual-cross-check`, `arabic-english-writer`) waits on the
  Arabic statements, and on confirming that Arabic PDF text extracts legibly.
- Price-dependent skills (`bond-analytics`, `liquidity-days-to-exit`,
  `etf-tracking-difference`) wait on the market-data licensing question, which
  is a legal question before it is a technical one. See `LEGAL.md`.
- The remaining four signature skills, and the "should"/"later" skills.
- 33 of 92 skills are still blocked, and the catalogue says why for each one:
  14 need a language model wired into *their* path, 4 need a filing parsed
  differently, 4 need a token offering document, 3 are not started, 2 need
  store-backed work that is not written, 2 need a sector template, 2 need a
  speech service and 2 need licensed price data. The Coverage screen keeps
  saying so until the code exists -- run `sanad coverage`, which counts the
  registry rather than repeating a number written here.
- 33 of the 100-page budget is unspent (67 read), deliberately: the next run
  should be aimed at a question, not at more pages.

## Note on git

The project has its own repository (`sanad-platform`, branch `main`). Stage files by
name; never `git add -A`. `data/filings/` and `data/clients/` are ignored: issuer PDFs
are not redistributed, and no client data is held.

## 30 Dec 2026: readiness, filings, tax, hardening

| Module | What it does |
|---|---|
| `sanad/config.py` | Every setting in one place, each overridable by a `SANAD_` variable: model, provider, page cap, app URL, demo mode, privacy contact, and the notice wording. |
| `sanad/access.py` | Who may decide each kind of approval. The public demo decides nothing. |
| `sanad/audit.py` | The decision log is a hash chain; `verify` reports a broken or edited line. |
| `sanad/privacy.py` | Refuses notes that contain an email, Emirates ID, phone number or IBAN. |
| `sanad/filings_view.py` | Says what each cited page is (statement, period, unit, printed page number), writes values in words, and explains similar documents and similar-sounding figures without assuming why they differ. `sanad pages` builds the index with no model call. |
| `sanad/calc/tax.py` | Taxable / tax-exempt / tax-uncertain per holding and income type, with the rule, its source and what is missing. Three investor profiles; everything else is uncertain. |
| `sanad/agents/llm.py` | Adds `AnthropicApi` (official SDK, refusal fallbacks) and `NoModel`; `make_model` picks one from `SANAD_MODEL_PROVIDER`. |
| `sanad/agents/clients.py` | The client store is scoped to one firm; lock timeout and full sync. |
| `tests/test_pages_render.py` | Renders every page in demo and normal mode and fails on any error. |

Still open: firm scoping of the decision and conversation logs (one file each), real
sign-in, and a by-eye phone check of the live app.
