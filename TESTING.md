# Testing evidence

Everything here can be re-run. On the public demo, open **③ Testing evidence**
and press *Run the graded questions*. On a copy of the code, run
`python -m pytest -q` (839 tests) and `python -m sanad eval` (25 graded
questions).

Results as of 24 Dec 2026.

## 1. Headline results

| Measure | Result | How measured |
|---|---|---|
| Graded questions | **25 / 25** | `sanad eval`, against `evals/golden.json` |
| — answers that should be given | **11 / 11** correct | each must match the expected figure and cite its pages |
| — questions that should be refused | **14 / 14** correctly refused | each refusal must name the missing figures |
| Automated tests | **839 passing, 0 failing** | `pytest -q` |
| Every page renders, demo and normal mode | **17 checks, 0 errors** | `tests/test_pages_render.py` |
| Skills verified against their own test cases | **59 run, 0 failures** | `sanad verify` |
| Cited facts in the evidence store | **2,777** across 11 companies (6 UAE-listed, 5 US), each with document, page and quote | `sanad conflicts` |
| Quotes re-checked against the PDFs when loaded | **0 refused** on the live run | `sanad ingest` |
| Genuine disagreements between documents | **2**, both Microsoft, both sent to a person (two different lines the reader gave one name); 0 among the UAE filings after 16 rounding pairs were reconciled | `sanad conflicts` |
| AI pages spent | **67 of a 100-page cap** (16 on the five US filings, 6 on CBD, GFH and Air Arabia) | the page ledger |
| Median time for the AI to read one page | **38 seconds** | page-ledger timestamps, 43 intervals |
| Time for the agents to run a goal, after reading | **under 0.2 seconds** (excluding the gap planner's PDF search, ~3.5 s) | the step timings in every run log |

A correct refusal counts as a pass. A system that answered all 25 questions
would score 11/25: it would be inventing 14 answers that the filings do not
support.

## 2. Standard and challenging cases: expected vs actual

| Case | Kind | Expected | Actual |
|---|---|---|---|
| Aldar: how leveraged is it? | standard | 0.98x net debt to EBITDA, from 4 cited figures, showing the 0.49x–0.98x spread from the hybrid notes | ✓ as expected; matches the company's own published 1.0x |
| Dubai Islamic Bank: do its capital ratios add up? | standard | Rebuild 15.51% from 6 cited figures on page 204 | ✓ 15.51%, agreeing with the 15.5% the bank publishes |
| Dubai Islamic Bank: why did the ratio move? | standard | Split 18.30% → 15.51% into capital and balance-sheet effects | ✓ |
| Emirates NBD: which regulatory floor binds? | standard | Total capital ratio: 16.6% against 14.57% | ✓ |
| Dubai Islamic Bank: room above the regulator's minimum | **challenging**: the minimums are in no page read | Refuse and name the 3 missing minimums; **do not borrow Emirates NBD's** | ✓ refused; the gap planner declines to spend pages because no page on disk completes the answer |
| A bank asked a corporate-leverage question | challenging | Refuse: a bank does not report total debt and EBITDA | ✓ refused, offering the analyses that do apply |
| Apple, Microsoft, NVIDIA, Amazon, Alphabet: how leveraged? | **challenging**: US 10-Ks print neither EBITDA nor total debt, and no hybrid notes | Answer in dollars, never converted; derive EBITDA (operating income + depreciation line) and total debt (sum of debt lines), each declared and cited | ✓ 0.43x, 0.08x, −0.02x, −0.13x, 0.11x (negative = more cash than debt); each checked by hand from the cited pages |
| Mixed currencies in one answer | adversarial | Refuse: no exchange rate is in any filing | ✓ refused (`test_global_holdings.py`) |
| Apple asked a bank-capital question | challenging | Refuse, offering the leverage question instead | ✓ refused |
| Commercial Bank of Dubai: do its capital ratios add up? | standard; AT1 printed as a dash | Rebuild 14.13% at 30 Jun 2026 from 6 cited figures; the dash read as a printed nil | ✓ 14.13%, agreeing with the 14.13% published |
| Air Arabia: how leveraged? | **challenging**: no operating-profit line, balance sheet is an image | Debt from the borrowings note; EBITDA = profit before tax + finance costs − finance income + depreciation, declared | ✓ 0.19x; hand check (1,515,068 − 1,072,692) ÷ 2,278,485 |
| GFH: room above the UAE regulator's floors? | challenging: a Bahrain-regulated bank | Refuse; never substitute the CBB's 12.5% for the CBUAE's floors | ✓ refused |
| A figure altered by one digit in a claim | **adversarial** | Publish gate blocks it | ✓ blocked (`test_banker.py`, `test_analyst.py`) |
| A claim more precise than its evidence ("17.9bn" from "18bn") | adversarial | Blocked | ✓ blocked (`test_coordinator.py`) |
| A press-release rounding ("11.6bn" vs 11,575mn) | challenging | Treated as agreement, not conflict | ✓ (`test_conflict_is_real.py`, 16 real pairs) |
| Two documents of equal standing disagree | challenging | Escalate to a person; publish nothing | ✓ (`test_orchestration_audit.py`) |
| An audited report and a presentation disagree | challenging | The audited figure may be published; the presentation's may not | ✓ (`test_orchestration_audit.py`) |
| A client's fund hides more of a company she already holds | challenging | Report the true 35.5% against a 30% limit, showing 31.0% held + 4.5% inside the fund | ✓ |
| A limit with no data to test it | challenging | Reported as *unknown*, never as kept | ✓ 3 limits unknown (`test_autopilot.py`) |
| A token advertising a 1-day exit that took 95 days | challenging | The measured exit is used | ✓ |
| A token valued above the developer's audited figure | challenging | "Not supported by the filing" | ✓ |
| The model returns text that is not JSON | failure | The page is recorded as rejected; nothing is invented | ✓ (`test_filings_reader.py`) |
| The model quotes text that is not on the page | failure | Challenged once, then rejected | ✓ (`test_filings_reader.py`) |
| The budget runs out mid-read | failure | Stop, keep what was paid for, report incomplete | ✓ (`test_reader_budget.py`, `test_stop_or_continue.py`) |
| An unknown company | out of scope | Refuse: "nothing has been read" | ✓ (`test_autopilot.py`) |

## 3. Failures we found, what we changed, and the retest

These failures were real. Each one was found on live filings or in an audit,
not in a fixture. Each is now pinned by a regression test.

| # | Found | Failure | Fix | Retest |
|---|---|---|---|---|
| 1 | First live read, 1 Nov | The model converted AED '000 into millions itself, so a model was doing arithmetic | Added `AED_000` as a unit the schema offers; "an instruction cannot forbid what the schema makes unavoidable" | Same page re-read: `202907 AED_000` ✓ |
| 2 | First multi-company run | 26 "conflicts", the first being DIB's CET1 vs Emirates NBD's: two different banks | Every fact carries its company | 0 false conflicts ✓ |
| 3 | Same run | Press-release rounding flagged as contradiction (16 pairs) | Agreement = overlap of the ranges each printed figure asserts | 16 real pairs locked as tests ✓ |
| 4 | Same run | The publish gate would have blocked a true "AED 11.6 billion" claim | Containment rule: a claim may round evidence, never be more precise than it | ✓ |
| 5 | Audit, 24 Dec | The publish gate read every company's disputes, so one dispute anywhere blocked everything | Disputes scoped to the company being published | ✓ `test_orchestration_audit.py` |
| 6 | Audit, 24 Dec | A dispute settled by document authority still blocked publication for ever | The winner may be published; the loser stays blocked | ✓ |
| 7 | Audit, 24 Dec | The daily briefing reported a made-up page spend (35) instead of the ledger's (45) | Reads the real ledger; says "unknown" when there is none | ✓ |
| 8 | Audit, 24 Dec | A blocked claim was still printed under the word BLOCKED | Withheld; the command exits non-zero | ✓ |
| 9 | Audit, 24 Dec | `fill --go` carried on to analysis after a failed load | Stops and says what to re-run | ✓ |
| 10 | Autopilot tests, 24 Dec | A step credited to an agent that does not own the skill | Ownership checked for every step of every goal | ✓ `test_every_step_is_taken_by_the_agent_that_owns_its_skill` |
| 11 | First US read, 24 Dec | Amazon's note prints "Less: current portion of long-term debt (2,748)"; summed with its sign, real debt was subtracted (−0.16x) | A debt line is counted at its size; the note says so | Hand check: (65,648 + 2,748 − 86,810) ÷ 145,731 = −0.13x ✓ |
| 12 | Same run | The publish gate dropped the minus sign, so a true −0.16x was blocked and a flipped 0.16x would have passed | A leading minus is part of the figure | ✓ both directions tested |
| 13 | Same run | A Microsoft dispute about deferred taxes blocked its leverage answer, which never uses that figure | When an answer names its inputs, only disputes about those inputs block it; the dispute still goes to a person | ✓ `test_a_dispute_the_answer_does_not_use_does_not_block_it` |
| 14 | Same run | The reader labelled Apple's and Microsoft's balance sheets "FY2025", not a date, so leverage refused | Fall back to the year-end figures; the citations show the period used | ✓ |
| 15 | UAE additions, 24 Dec | CBD's rebuild refused: the reader wrote "tier2_capital", the check wanted "total_tier2_capital" | Common names for the same capital line accepted, the citation shows which | ✓ 14.13% |
| 16 | Same run | Air Arabia's balance sheet page is an image: one page spent, no facts | Debt read from the borrowings note instead; image pages are a known limit (no OCR) | ✓ |

## 4. Bilingual check (real filing)

Emirates NBD's Q3 2026 statements in Arabic and English, 35 pages compared
figure by figure: **156 figures punctuated differently** (155 where the Arabic
uses a full stop for the English comma, 1 the other way). **No value differs.**
Read literally, each would be out by a factor of 10 or 1,000, which is why the
check exists.

## 5a. Hold-out test of the forecast method

`python -m sanad backtest` hides the latest year of every money figure with three cited annual values, predicts it with the unchanged trend forecaster, and checks it against the filing. Result today: **6.2%** median miss across 70 figures, against **17.5%** for "same as last year"; 38 of 70 within 10%. NVIDIA is the honest failure: 47.6% against 36.2%, because its growth slowed. Losses and outflows (36 figures) are skipped and counted, not scored. Held in place by `tests/test_backtest.py` (7 tests), including that the test never writes to the live forecast log.

## 5. Forecasts, to be scored later

Four FY2026 forecasts were frozen on 9 Dec 2026, before the results, and cannot
be edited (`test_forecasts.py`). They will be scored against the published
results. This is the one accuracy claim we deliberately cannot make yet.

## 6. Known limitations

- Eleven issuers have been read: Aldar, Dubai Islamic Bank, Emirates NBD, Commercial Bank of Dubai, GFH and Air Arabia, plus Apple, Microsoft, NVIDIA, Amazon and Alphabet. Answer coverage is 4 analyses.
- Not covered: insurers (no solvency check is built), currencies other than dirhams and US dollars (e.g. Agility, in Kuwaiti dinars), and pages that are images rather than text (no OCR). Aramex's filing could not be fetched automatically; its site refuses automated downloads.
- The client and the token are fictional test cases.
- 33 of 92 skills are not built. Each one's blocker is shown on the Skills screen.
- The AI reader runs on the operator's machine. The public demo shows its log and does not read live.
- Four wealth managers were interviewed and their eight requests built (`docs/validation/interview-feedback.json`). No adviser has yet run SANAD on their own clients; that is the pilot.
- The tax view covers three investor profiles and three income types under UAE and US rules checked on 30 Dec 2026. Every other case is reported as uncertain, never guessed (`tests/test_tax.py`).
- Firms are separated in the client store (`tests/test_clients.py`), but there is no real sign-in: roles on the approvals form are self-declared, and the public demo records nothing.
