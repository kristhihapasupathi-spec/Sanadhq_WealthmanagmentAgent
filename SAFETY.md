# Trust, safety and human oversight

SANAD is built on one rule: **AI reads, code calculates, people decide.** Each
promise below is enforced in code, and the test that enforces it is named, so
none of it rests on our word.

## What the agents can see

| Data | Who sees it | Reaches the AI model? |
|---|---|---|
| Public filings: annual reports, investor decks, press releases | Filings Reader | **Yes**: one page at a time, with no tools enabled and a single turn (`--allowed-tools ""`, `--max-turns 1`) |
| Cited facts: figure, document, page, short quote | All agents | No |
| Client policies and holdings | Client Profile Specialist, Risk & Compliance | **Never.** Enforced by an import-graph test: no module that can call the model can import the client store (`tests/test_data_boundary.py`) |
| Real personal data | Nobody | **None is held.** The client store refuses any client not marked fictional (`test_a_client_who_is_not_marked_fictional_is_refused`), until UAE PDPL (Federal Decree-Law No. 45 of 2021) obligations are met. `data/clients/` is excluded from the repository. |

Filings are the issuers' copyright. They stay on the machine that read them
and are never committed (`.gitignore`). The evidence store keeps only the
document name, page and a short quote. See `LEGAL.md`.

## When a person must approve

| Moment | What happens |
|---|---|
| Spending AI pages | The Chief Investment Officer's plan states the pages and their cost, then **waits**. Nothing is read until the operator runs `sanad fill … --go`. Every call is charged to the ledger **before** it is made, against a hard 100-page cap (`tests/test_reader_budget.py`, `tests/test_budget.py`). |
| Publishing an answer | The Chief Risk & Compliance Officer's publish gate must allow it. It does not report to the CIO, so the side whose work is blocked cannot overrule the block. |
| Using an answer with a client | Every run ends with **Your decision**. SANAD never sends anything to a client. |
| Two sources disagree | An audited report outranks a presentation, which outranks a press release. Two documents of **equal** standing go to a person. |
| Recommending a trade or a token | Never. SANAD lists breaches of the client's own signed policy; advice is licensed activity and stays with the adviser. |

## How uncertainty, failure and out-of-scope requests are handled

- **A figure nobody read is blocked.** The publish gate rejects any number in a claim that is not in evidence, or derived from evidence and declared (`tests/test_analyst.py`, `tests/test_banker.py`).
- **A quote that is not on its page is rejected at intake.** The model is challenged once, and then the fact is dropped.
- **Missing is not zero.** A rule with no data reports *unknown*, never *kept*. A Sharia screen with no market value returns *unknown*, never *pass*.
- **A question the evidence cannot answer is refused,** naming the exact missing figures. In the graded set, 14 of 25 questions should be refused, and all 14 are.
- **Another company's figures are never borrowed.** Evidence, disputes and the publish gate are all scoped to one company (`tests/test_orchestration_audit.py`).
- **A failed step stops the run and says so.** A model error, a timeout, a reply that cannot be parsed, an exhausted budget or a failed load is reported, never hidden.
- **Unknown companies and unsupported questions** are refused with the list of what SANAD *can* do.

## What is simulated, and what is not built

- **Simulated:** the client FATIMA and the tokenised tower are fictional test cases, labelled wherever they appear.
- **Recorded:** on the public demo, the AI model's reading is shown from its execution log, because the filings and the model access stay on the operator's machine.
- **Not built yet:** 33 of 92 skills, including the Arabic/English Report Writer (needs a connected language model), token offering-document reading, an insurance solvency check (no insurer has been read; asked about one, SANAD says it has no evidence rather than guess), currencies other than dirhams and US dollars (a Kuwaiti-dinar filing such as Agility's is refused, never converted), licensed price data, and automatic licence checks on platforms. The last is deliberately left manual: a wrong answer about whether a firm is licensed is worse than none.

## Security of the public demo

The demo page is read-only on SANAD's evidence. It makes **no** AI calls, holds no API keys, accepts no uploads, and stores no personal data. A judge's changes to the fictional client or token live only in that browser session.
