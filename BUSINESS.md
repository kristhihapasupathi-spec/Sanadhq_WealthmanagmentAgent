# Business viability

## The problem, and who pays for it

UAE wealth managers and family offices must show that every holding they put in
front of a client is **suitable** and **backed by evidence**. Today that means
an analyst reading 200-page annual reports by hand, a compliance officer
re-checking the numbers, and a policy document checked against a spreadsheet,
for every client and every review.

| Customer | Why they buy | Who signs |
|---|---|---|
| **Boutique wealth managers in DIFC and ADGM** (first target) | Too small for an in-house research team; still carry the full suitability duty | Managing partner / CIO |
| **Single- and multi-family offices** | Concentrated holdings in local issuers, plus real-estate tokens now on offer | Head of the family office |
| **Private banks' advisory desks** (later) | Volume of client reviews; an audit trail regulators can follow | Head of advisory / compliance |

Market size, as published by DIFC (June 2026; **verify the source before
quoting**): 600+ wealth and asset managers and 1,408 family-related entities in
DIFC alone, before ADGM.

## What SANAD costs to run (per task)

SANAD's design keeps AI cost small. The model is used **only to read pages**,
and each page is read once: every later question about that company reuses the
cited facts at **zero AI cost**. Calculating, checking, routing and gating are
ordinary code, measured at under 0.2 seconds per goal.

| Item | Measured | Cost |
|---|---|---|
| Input sent per page | ~2,100 characters of instructions + median 1,900 characters of page text ≈ **1,200 tokens** | Opus 5.5 at $4 / million → **$0.005** |
| Output per page | ~36 facts as JSON ≈ 2,000 tokens, plus the model's reasoning (estimate: 1,000–3,000) ≈ **3,000–5,000 tokens** | Opus 5.5 at $20 / million → **$0.06–$0.10** |
| **One page read** | | **≈ $0.07–$0.11** *(estimate; prices: Anthropic list, Nov 2026)* |
| One company, one reporting period | 10–20 pages chosen by the free Scout from 200+ | **≈ $1–$2** |
| A goal run (company question, client review, token check) | No AI calls | **$0.00** |
| Hosting the demo | Streamlit Community Cloud | $0 |

Token counts per page are estimates from measured characters. They will be
replaced with the model's reported usage once the reader is switched from the
operator's subscription to the API. A cheaper model (Sonnet 5.5 at $2 / $10)
would roughly halve this, but only if the graded questions still score 16/16.

**Time.** A person reading and checking the 45 pages SANAD has read would need
**several hours** (estimate: at 5–10 minutes a page to find, transcribe and
cross-check the figures, 4–7½ hours). SANAD's model reads at a measured median
of **38 seconds a page** (under 30 minutes for all 45), and each later answer
takes under a second.

## Pricing hypothesis (to be tested in customer conversations)

| Plan | Price (hypothesis) | Includes |
|---|---|---|
| Boutique | AED 3,500 / month | Up to 40 client reviews a month; 25 UAE issuers kept current |
| Family office | AED 7,500 / month | Unlimited reviews; tokenised-asset checks; custom policy rules |
| Enterprise | Priced per desk | Private deployment; their own model account; audit export |

AI reading for 25 issuers × 4 reports a year at ~$1–$2 each is $100–$200 a
year, or about **AED 31–61 a month** (at AED 3.67 per dollar): under 2% of the
Boutique price, before hosting and support. **No
customer has agreed to any price yet.** This is the hypothesis the first ten
conversations must confirm or kill.

## Competitors

| | What it does | Where SANAD differs |
|---|---|---|
| **AlphaSense, Hebbia, Rogo** | AI research over filings for analysts and bankers | Global and analyst-facing. No client policy, no suitability, and no refusal when evidence is missing |
| **Clerent** (DIFC; reported launch Dec 2026, **unverified**) | Governed AI platform for private wealth, suitability-aware workflows | Closest competitor. SANAD's difference: every figure is cited to a page, and SANAD refuses publicly rather than estimating |
| **WealthAi** | Compliance tooling; a suitability agent is planned | Process compliance, not reading the evidence behind holdings |
| **CUSP Wealth** | UAE robo-adviser | Serves retail investors directly; SANAD serves the adviser |
| **Excel + an analyst** | Today's real competitor | Hours per client review; no audit trail from figure to page |

## Route to market

1. **Now to Feb 2027:** ten conversations with DIFC/ADGM boutique managers and family offices (under way). Two free pilots on their real policy (their data stays on their own machine).
2. **2027:** paid pilots. The DIFC Innovation Hub and ADGM's regulatory sandbox, if the pilots need regulated client data.
3. **Funding:** bootstrapped through the pilots. A pre-seed round only once pilots convert, to pay for licensed price data and an Arabic-first Report Writer.

## What would stop this

- Advisers will not trust AI with suitability. *SANAD's answer:* it never makes a recommendation; it shows evidence and breaches, and a person decides.
- PDPL (the UAE's data-protection law) and data residency. *Answer:* client data never reaches the model (enforced by a test); a private deployment keeps it on the customer's own machines.
- A large platform adds the same feature. *Answer:* local issuers, Arabic filings, Sharia screens and tokenised UAE property are a niche the global tools serve poorly.
