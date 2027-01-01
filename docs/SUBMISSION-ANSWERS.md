# Portal answers: paste-ready, in the order of the entry form

The order follows the official walkthrough video of the entry form
(create-ai-agents-championship.awardsplatform.com › Start entry). Each answer is
**under 250 words**; the form shows its limit in the top-right corner of each box.
Every figure is from TESTING.md, BUSINESS.md, VALIDATION.md or the app.
**(estimate)** marks what is not measured. Check each answer against the deck and
videos: they must tell the same story.

You fill in yourself: team lead name, contact email, residency (UAE resident),
team size and each member's email, mobile, age, gender, nationality and country.
Count yourself as a team member.

---

## Page 1: Entry details

- **AI agent business name:** SANAD (سند)
- **Category:** Business
- **Industry:** Financial services: wealth management
- **Technology:** AI agents, document AI

---

## Page 2: The business

### Agent description and hook
SANAD is a team of 14 AI agents that proves every holding a UAE wealth manager puts in front of a client. It reads company filings in English and Arabic and rebuilds each figure, citing the PDF page and the page number printed on it. It checks each holding against the policy the client signed, and refuses when the evidence is missing, naming what is missing instead of guessing. AI reads, code calculates, people decide: nothing reaches a client until a person approves it.

### Problem statement
Before a wealth manager puts a company in front of a client, they must be able to show it suits that client. In practice an analyst reads 200-page annual reports by hand. Finding and checking the figures on 45 pages takes 4–7½ hours **(estimate)**, and there is no trail from a figure back to its page, so compliance re-checks everything. In a UK survey, 72% of advisers spend 1–7 hours on one suitability report. The pressure is rising: the DFSA is reviewing suitability at UAE firms, and clients are now offered tokenised property and global shares with new claims to check. Boutique managers carry the same duty as a private bank, without a research team.

### Proposed AI business solution
An adviser gives SANAD one goal: analyse a company, review a client, or check a tokenised property. The Coordinator agent works out what the evidence on file can already answer. If a page needs reading, it asks before spending the reading budget. The Filings Reader quotes each figure with its page, and a Fact Checker re-matches every quote to the PDF. Analyst agents then calculate in code (ratios, the client's 12 limits, fee stacks and tax treatment), and a publish gate blocks any figure that is not in evidence. The result (a cited answer, a list of breaches, or a refusal) waits for a person on the Approvals page. Measured on real filings: 25/25 graded questions right (11 answers, 14 correct refusals), 38 seconds to read a page, and $0.07–0.11 per page read once, then $0 for every answer after.

### Existing solutions and our unique selling point
Today a firm uses an analyst with Excel, or a research seat: AlphaSense, Hebbia or Rogo cost about $15–25k a seat a year. Clerent (DIFC, Dec 2026) offers governed AI across the client lifecycle, including recommendations. Aveni (UK) drafts suitability reports from conversations. BridgeWise rates stocks, including in Arabic. None of them check a holding against the client's own signed policy, trace every figure to its page, or refuse when the evidence is missing. **SANAD's USP:** it never recommends; it proves or refuses, with a page-level trail a regulator can follow, for a whole firm at less than the cost of one research seat.

### Ideal customer persona
The managing partner of a 5-adviser boutique wealth manager in DIFC or ADGM. They are often a former private banker, typically aged 35–55 **(our assumption)**, and report to the DFSA or FSRA. Their clients are UAE residents and expatriates holding local and global shares, sukuk and, increasingly, tokenised property. Frustrations: the same suitability duty as a private bank with no research team, hours per client review, and no audit trail. They would use SANAD at every client review (monthly or quarterly) and before every new holding. The adviser and compliance officer use it, the firm pays, and the managing partner or CIO decides. We interviewed 4 wealth managers; their 8 requests are built into the product.

---

## Page 3: Product and market

### Functionality and capabilities
- **Company analysis:** answers questions about 11 companies (6 UAE & GCC, 5 Global holdings) from 2,777 cited facts, with the PDF and printed page for each.
- **Client review:** retests all 12 limits of a client's signed policy, looks inside funds, and lists breaches, warnings and unknowns (unknowns are never treated as fine).
- **Token check:** tests a tokenised property's claims against its audited accounts.
- **Tax view:** whether each holding is taxable, tax-exempt or tax-uncertain, by country, investor type and income type, with sources.
- **Refusals:** names the missing figures and spends nothing.
- **Approvals with roles**, a tamper-evident decision log, and an office dashboard showing the 14 agents at work.

### Target market and size
- **TAM:** global wealth-management software, about USD 12bn by 2030 (Grand View Research).
- **SAM:** about 790 wealth and asset managers in the UAE's financial free zones: 592 in DIFC (H1 2026, as reported) and 199 in ADGM (Q3 2026).
- **SOM:** about 260 of them advise private clients **(estimate)**; the goal is 43 paying firms by end 2028.

We start in DIFC and ADGM, then expand to the wider GCC in 2028, where the same Arabic/English filings, Sharia screens and sukuk apply.

### Market opportunity and demand
- The DFSA is reviewing suitability at UAE firms (Dear SEO letter, 28 Nov 2025).
- 71% of DIFC firms use AI, but fewer than 20% use it in compliance.
- Investors are funding this problem: Aveni raised £12m for AI suitability, and BridgeWise raised $21m with Emirates NBD taking part.
- Clients are being offered tokenised property and global shares, which add claims to check.
- Our 4 wealth-manager interviews asked for readable figures, page-level evidence, tax treatment and an audit trail.

### Competitors
- **Clerent** (DIFC, Dec 2026): governed AI across the client lifecycle, including recommendations.
- **WealthAi** (London): compliance monitoring; its suitability agent is not yet live.
- **AlphaSense, Hebbia, Rogo:** AI research over filings, about $15–25k a seat; no knowledge of the client.
- **BridgeWise:** AI stock ratings, including Arabic; a possible data partner.
- **Aveni** (UK, £12m raised): suitability reports drafted from adviser conversations.
- **CUSP:** a retail robo-adviser.
- **Excel plus an analyst:** the real competitor today.

None of them judge a holding against that client's own signed policy with a page-level trail, and none refuse when evidence is missing.

### Key differentiators and unique value proposition
1. **Proves or refuses, never recommends.** A publish gate blocks any figure that isn't in evidence, which keeps SANAD on the right side of advice rules.
2. **The client's own policy.** Each holding is tested against the limits the client signed, not a generic rating.
3. **Evidence compounds.** Each page is read once and reused for every client at no AI cost; the store already holds 2,777 cited facts.
4. **Built for UAE depth:** Arabic and English filings, Sharia screens, sukuk and tokenised property.
5. **Built for the regulator:** roles, approvals and a tamper-evident log.
6. **A track record that can't be backdated:** forecasts frozen on 9 Dec 2026 will be scored in the open.

Value: a review in minutes instead of hours, for less than one research seat.

### Go-to-market plan
- **Q1 2027:** founder-led outreach in DIFC and ADGM through the SP Jain network and DIFC FinTech Hive events. Ten more conversations, and three free 60-day pilots on one anonymised client policy each.
- **Q2:** two compliance consultancies signed as partners who refer clients.
- **Q3:** first paid conversions; apply for the DIFC Innovation Licence.
- **Q4:** 8 Boutique and 3 Professional customers, about AED 0.47m a year **(estimate)**.

Budget: AED 35,000 for sales and events in year one. Measures: pilot-to-paid conversion, reviews run per client per month, and retention after 90 days.

### Revenue model
The firm pays a monthly subscription:
- Boutique: AED 2,500
- Professional: AED 6,500
- Enterprise: from AED 25,000

These prices are hypotheses, to be tested in pilots.

Cost per task:
- one page read once: $0.07–0.11 (Anthropic list price)
- one company per reporting period: about $1–2
- each goal run: $0, because answers make no AI call

AI is under 3% of the Boutique fee, so gross margin is 93–95% **(estimate)**. Break-even is about 13 Boutique customers, or 22 in a bad year **(estimate)**. A pre-seed round of about USD 500k follows the first 5 paying customers.

### Scalability and future development
Cost barely grows with users. Answers come from stored evidence, so a new user or client adds almost nothing, and each new company is read once per reporting period. Performance holds because each goal runs in under 0.2 seconds of code once the evidence is stored. Next:
- real sign-in and commercial AI terms (Q1 2027)
- a firm live on its own clients by May 2027
- an Arabic/English report writer, licensed price data and insurers
- the GCC in 2028

---

## Page 4: Technical

### Development approach
Full-stack, built from scratch in Python by the two founders, Kristhiha Pasupathi and Sathvik Sakinala: 14 agents, 59 working skills and 844 automated tests. There is no low-code layer.

### Technology stack
- **AI model:** Claude Opus 5.5 (Anthropic), used only to read filing pages. It runs through Claude Code today and is ready for Anthropic's API, with fallback models.
- **Code:** Python 3.12. All calculations use exact decimals, never the AI.
- **PDF text:** pypdf.
- **Evidence store and decision log:** SQLite.
- **Interface:** Streamlit, hosted on Streamlit Community Cloud, plus an HTML office dashboard.

### AI agent architecture and workflow
**Input:** an adviser's goal: a company question, a client review, or a token check.

**Workflow:**
1. The Coordinator (Saqr) plans what the evidence on file can answer.
2. If a page must be read, it asks a person to approve the spend; the budget is capped at 100 pages.
3. The Filings Reader reads the page and quotes each figure with its PDF page and printed page.
4. The Fact Checker re-matches each quote to the PDF.
5. Analysts (debt, banking, property, Sharia, wrapper) calculate in code.
6. The Client Profile Specialist tests the client's 12 limits.
7. The publish gate blocks unproven figures.
8. The result waits for a person on the Approvals page.

**Output:** a cited answer, a breach list or a refusal, each recorded in a tamper-evident log.

### Data sources and integration
- Public annual and interim reports of 11 listed companies, in English and Arabic: 6 UAE & GCC and 5 Global holdings.
- Fictional client policies and a fictional tokenised property, for testing.
- No client data is used, and none reaches the AI.
- Planned: licensed price data, and firms' own portfolio exports during pilots.

### Testing, performance and reliability
- 844 automated tests run on every change.
- 25 of 25 graded questions right: 11 answers and 14 correct refusals.
- Median time to read a page: 38 seconds over 43 reads. A goal runs in under 0.2 seconds.
- Forecast hold-out: 6.2% median miss, against 17.5% for "same as last year".

Failures found on real filings, each fixed and retested:
- The AI converted AED '000 to millions itself; now units stay as printed and only code does the maths.
- 26 "conflicts" turned out to be two different banks; now every fact carries its company.
- Press-release rounding was flagged as a contradiction; now figures agree when the printed ranges overlap.
- One company's dispute blocked every company; disputes are now scoped to their company.

### Data privacy, security and human oversight
**Privacy:**
- Client data never reaches the AI, and a test fails the build if it could.
- Only fictional clients can be stored. Personal data typed into notes is refused.
- The public demo records nothing.
- A privacy contact is published in the app.
- Real client data waits for a UAE PDPL legal review.

**Security:**
- Client records are separated by firm.
- Roles are required for every approval.
- Every decision is written to a hash-chained, tamper-evident log.

**Human oversight:** a person approves page spend, every published answer, each client breach list, and any dispute between equal sources. When evidence is missing, SANAD refuses and names it, and missing is never treated as zero. Out-of-scope requests (insurers, other currencies, unknown companies) are refused, with a list of what SANAD can do.

---

## Page 5: Uploads

- **Pitch video:** one 6-minute MP4 (the 2-minute demo plus 4 minutes of the deck), as a direct upload or an unlisted YouTube link.
- **Pitch deck:** `docs/deck/SANAD-deck.pptx`, 14 slides (the limit is 12–15).
- **Prototype link:** https://sanad-uae.streamlit.app
- **Login credentials:** No login credentials needed. Open the link: it runs as a public demo with sample data.
- **Technical documentation (optional):** a PDF of README.md, TESTING.md and SAFETY.md if you wish; it doesn't change the score.

Then tick the terms and conditions and submit. Wait for the "thank you for submitting" message.
