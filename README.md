# SANAD · سند

**A team of AI agents for UAE wealth managers.** Give SANAD a goal, such as
"review this client's portfolio" or "check this tokenised property before it
goes to her". The agents plan the steps, read the filings, check every holding
against the policy the client signed, and return a cited result for a person to
approve. When the evidence is not there, SANAD refuses and says exactly what is
missing.

> AI reads · code calculates · people decide

## Try it (no setup)

**Live demo:** *the Streamlit link goes here after deployment*

1. **① Give SANAD a goal.** Pick one of three goals and press *Run the agents*. Each step shows which agent acted, why, which tool it used, what it got and how long it took.
   - *Company question:* try Aldar (answered, 0.98x), then Dubai Islamic Bank with the "room above the regulator's floors" question (refused, with the missing figures named and no money spent).
   - *Client review:* change the fictional client's holdings or limits and run it again.
   - *Token check:* change the tokenised tower's terms and run it again.
2. **② Execution logs:** every page the AI model has read, against its 100-page cap, and every goal run.
3. **③ Testing evidence:** run the 25 graded questions live (25/25).
4. **④ Evidence store:** every figure SANAD may use, with its document, page and quote.
5. **⑤ Safety & limits** · **⑥ Office view:** a visual replay of four scenarios.

## How it qualifies as an AI agent

| The guide asks for | SANAD |
|---|---|
| Receive a goal | Three goals: a company question, a client review, a token check |
| Determine the steps | The Coordinator (Saqr) routes the goal to the analyses that the evidence can answer; the CIO decides whether a reading is worth its cost |
| Use tools and data | 59 working skills: page reading, ratio rebuilding, policy rules, fund look-through, token fee stacks, a publish gate |
| Take action | Reads filings within a page budget, records cited facts, blocks unsupported claims, logs every step |
| Return a result | A cited answer, a list of breaches or a refusal, ending in **Your decision** for a person |

## What is real, simulated and not built

- **Real:** filings of eleven companies: Aldar Properties, Dubai Islamic Bank, Emirates NBD, Commercial Bank of Dubai, GFH and Air Arabia, and the latest annual reports of Apple, Microsoft, NVIDIA, Amazon and Alphabet. 67 pages read by the AI model; 2,777 cited facts. Each cited page is labelled with its statement (income statement, balance sheet, cash flow, notes…), its PDF page and its printed page number.
- **Companies page:** for each listed company, up to five years of reported lines, the standard ratios, what the market pays (P/E, P/B, dividend yield, EV/EBITDA with its lease basis checked), a DCF or justified price to book on assumptions a person sets and records, and for banks capital, asset quality and liquidity against cited floors. Every figure links to its page.
- **Tax view:** each holding marked taxable, tax-exempt or tax-uncertain for three investor profiles (UAE resident, US person in the UAE, not known), by dividends, interest and gains, with the rule, its official source and what is missing. General information, not tax advice.
- **Demo safeguards:** the public demo records no decisions and accepts no personal data; a banner, disclaimer and AI-use notice are on every page. See `docs/READINESS.md`.
- **Simulated (labelled wherever it appears):** the client FATIMA and the tokenised tower TOK-PROP-001. No real person's data is held.
- **Recorded on the public demo:** the AI model's reading. It runs on the operator's machine with a person's approval; the demo shows its log.
- **Not built:** 33 of 92 skills, each listed with its blocker. Examples: the Arabic/English Report Writer, and reading token offering documents.

## Submission documents

| | |
|---|---|
| `TESTING.md` | Test results, hard cases, failures found and fixed |
| `SAFETY.md` | Data boundaries, human approval points, failure handling |
| `BUSINESS.md` | Customers, cost per task, pricing hypothesis, competitors |
| `LEGAL.md` | Filings copyright, data handling, licences, regulatory questions |
| `docs/READINESS.md` | Submission, pilot and charging checklists; what needs an expert |
| `docs/ENGINEERING.md` | The full engineering log |

## Run it yourself

```bash
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest -q                 # 839 tests
.venv/Scripts/python -m sanad eval                # 25 graded questions
.venv/Scripts/python -m sanad backtest            # hide a year, predict it, check it
.venv/Scripts/python -m sanad goal company aldar  # one goal, every step printed
.venv/Scripts/python -m streamlit run app.py      # the judges' interface
```

Not investment advice. SANAD does not recommend trades; it shows evidence and breaches of a client's own policy.
