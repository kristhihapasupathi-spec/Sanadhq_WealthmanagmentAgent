# Answers for the submission portal

The portal asks the questions of the **AI Agent Business Canvas** (12 sections) and the
**AI Agent Card** (13 prompts). The answers are drafted below from what the repository
shows; copy them in and adjust the wording. Every figure is from TESTING.md, BUSINESS.md
or the app. **(estimate)** marks figures that are not measured.

Keep them consistent with the deck and videos; the guide asks that all three tell the same story.

---

## AI Agent Business Canvas

### 1. Problem
- **What problem:** before a wealth manager puts a company in front of a client, they must prove it suits that client. Today that means reading 200-page filings by hand, with no trail from a figure to its page.
- **Who has it, how often:** advisers and compliance officers at DIFC and ADGM wealth managers, at every client review and every new holding.
- **What it costs:** 4–7½ hours to find and check figures on 45 pages **(estimate)**. In a UK survey, 72% of advisers spend 1–7 hours on one suitability report.
- **Evidence it exists:** the DFSA is reviewing suitability at UAE firms (Dear SEO letter, 28 Nov 2025). AI suitability start-ups have raised money: Aveni £12m, BridgeWise $21m with Emirates NBD taking part.

### 2. Market opportunity
- **Size:** global wealth-management software is about USD 12bn by 2030 (Grand View Research).
- **TAM / SAM / SOM:**
  - TAM: that USD 12bn.
  - SAM: about 790 managers, 592 in DIFC and 199 in ADGM (2026).
  - SOM: about 260 of them advising private clients **(estimate)**; the goal is 43 customers by end 2028.
- **Demand evidence:** the regulator's review, the funding rounds above, and the 71% of DIFC firms using AI while under 20% use it in compliance.
- **First segment:** boutique managers in DIFC and ADGM with no in-house research.

### 3. Solution
- **The end-to-end task:** given a goal (a company question, a client review or a token check), SANAD reads the filings, rebuilds the figures, tests the client's signed limits, and returns a cited answer, a list of breaches, or a refusal, for a person to decide.
- **Why an agent, not an app or chatbot:**
  - It plans which evidence can answer the goal.
  - It reads unstructured Arabic and English PDFs.
  - It asks before spending its reading budget.
  - It refuses instead of guessing. A chatbot answers even without evidence.
- **Trigger and result:** an adviser starts a task. The result waits on the Approvals page.
- **Working today:**
  - 14 agents and 59 working skills
  - 11 companies read, with 2,777 cited facts
  - a client review, token checks and a tax view
  - the live app at sanad-uae.streamlit.app

### 4. Current solutions
- **How it's done today:** an analyst with Excel. Research tools like AlphaSense, Hebbia and Rogo cost about $15–25k a seat.
- **Where they fall short:** none of them know the client's signed policy, none trace each figure to its page, and none refuse when evidence is missing.
- **What makes users switch:** a review in minutes instead of hours, with a trail a regulator can follow, for less than one research seat.

### 5. Target audience
- **Who benefits:** advisers and compliance officers, and through them, their clients.
- **Who uses and who pays:** the adviser and compliance officer use it. The firm pays. The managing partner or CIO decides.
- **Industries:** wealth and asset management and family offices in DIFC and ADGM; later, private-bank advisory desks.
- **How to reach first users:** founder-led, through the SP Jain and alumni networks, DIFC FinTech Hive events and direct outreach, with a free 60-day pilot.

### 6. Ideal customer persona
- **Who and their day:** the managing partner of a 5-adviser DIFC boutique, who reviews client portfolios and answers to the DFSA.
- **Frustrations:** the same duty as a private bank, with no research team. Hours per review, and no audit trail.
- **How often they'd use it:** at every client review (monthly or quarterly) and before every new holding.
- **Proof from real users:** we interviewed 4 wealth managers. They asked for readable figures (unit, period, statement), the exact PDF and printed page behind each number, an explanation of look-alike documents, how each holding is taxed, roles and an audit trail, clear legal wording, plainer agent names and a phone layout. All 8 are built and live (app › Impact › Customer conversations). Price and pilot interest were not yet tested; that is the next 10 conversations.

### 7. Key differentiators
- **Hard to replace:** evidence compounds. Each page is read once and reused for every client at no AI cost. The store already holds 2,777 cited facts.
- **Unique workflow:**
  - a publish gate that blocks any unproven figure
  - refusals that name the missing figures
  - Arabic and English filings cross-checked
  - Sharia screens and tokenised-property checks
- **Better than alternatives:** it adds the client's own policy and a page-level trail. It never makes recommendations.
- **Measurable value:**
  - 25/25 graded questions right, 14 of them correct refusals
  - 38 seconds to read a page (median)
  - a goal runs in under 0.2 seconds

### 8. Competitors
- **Direct:** Clerent (DIFC, Dec 2026) does governed AI across the client lifecycle, including recommendations. WealthAi (London) does compliance monitoring; its suitability agent is not yet live.
- **Indirect:**
  - AlphaSense, Hebbia and Rogo (research)
  - BridgeWise (stock ratings; a possible data partner)
  - Aveni (UK; suitability reports from conversations)
  - CUSP (a retail robo-adviser)
- **Comparison:** research seats cost $15–25k a year and know nothing about the client. SANAD costs AED 2,500 a month for the whole firm **(estimate)**, and checks each holding against that client's policy.
- **Lasting edge:** the compounding evidence store, a method built for the regulator, UAE depth, and a forecast track record that cannot be backdated.

### 9. Go-to-market plan
- **First customers:** a free 60-day pilot on one anonymised client policy.
- **Channels:** direct founder sales; compliance consultancies as partners; later, data platforms.
- **6–12 month plan:**
  - Q1 2027: 10 conversations and 3 pilots
  - Q2: 2 consultancy partners
  - Q3: first paid conversions and the DIFC Innovation Licence
  - Q4: 8 Boutique and 3 Professional customers, about AED 0.47m a year **(estimate)**
- **Measures:** pilot-to-paid conversion, reviews run per client per month, and retention after 90 days.

### 10. Commercial model
- **Who pays, for what:** the firm pays a monthly subscription:
  - Boutique: AED 2,500
  - Professional: AED 6,500
  - Enterprise: from AED 25,000

  These are hypotheses, not yet agreed by any customer.
- **Cost per task:**
  - $0.07–0.11 per page read, once
  - $1–2 per company per reporting period
  - $0 per goal run, since answers make no AI call

  Retries are rare because each page is read once and stored.
- **Margin with volume:** AI is under 3% of the Boutique fee. Gross margin is 93–95% **(estimate)**. Break-even is 12 Boutique customers, or 22 in a worst case **(estimate)**.
- **Funding:** the founder's salary is deferred in year one. A pre-seed round of about USD 500k comes after 5 paying customers.

### 11. Operational & agent model
- **Models, tools, data:**
  - Claude Opus 5.5 reads filing pages; it is the only AI step.
  - Python code does all calculations, using Decimal.
  - Evidence is kept in SQLite.
  - The app runs on Streamlit.
  - Sources are public company filings in PDF.
- **Workflow and approval points:**
  - goal → Coordinator plans → Filings Reader reads, within an approved page budget → analysts calculate → publish gate → a person approves
  - Approvals cover evidence disputes, answer sign-off, client breach lists and page spend.
- **Data protection:**
  - Client data never reaches the AI; a test fails the build if it could.
  - Only fictional clients can be stored.
  - The public demo records nothing and refuses personal data.
  - Decisions go into a tamper-evident, hash-chained log.
- **Reliability evidence:** 844 automated tests, 25/25 graded questions, and failures found on real filings that were fixed and retested (see TESTING.md).

### 12. Key partners & scale
- **Essential partners:** the AI model provider (to move to Anthropic's commercial API), a licensed price-data vendor, compliance consultancies and pilot firms.
- **Risks:**
  - regulatory scope (SCA, DFSA and FSRA questions for a lawyer)
  - prices not yet validated
  - only 4 interviews so far; price and pilot interest not yet tested
  - the trademark search is pending
- **More users:** answers make no AI call, so more users add almost no cost. Each new company is read once.
- **Next resources:**
  - a second engineer
  - a wealth-management adviser
  - regulatory counsel
  - the DIFC Innovation Licence
  - about USD 500k pre-seed after 5 paying customers

---

## AI Agent Card

1. **Defined task:** prove or refuse each figure behind a client's holdings. Read the company's filings, rebuild the figures with citations, and test them against the client's signed policy.
2. **Trigger:** an adviser starts a task in the app: *Analyse a company*, *Review a client* or *Check a token*.
3. **Workflow:**
   1. The Coordinator works out what the evidence on file can answer.
   2. If a page needs reading, it asks for approval to spend from the page budget.
   3. The Filings Reader reads the page, quoting each figure with its page.
   4. A fact checker re-matches each quote to the PDF.
   5. Analysts calculate in code: ratios, limits and fee stacks.
   6. The publish gate blocks any figure that is not in evidence.
   7. The result waits for a person on the Approvals page.
4. **Tools and integrations:**
   - Claude Opus 5.5 reads pages. It runs headless through Claude Code today, and is ready for Anthropic's API.
   - pypdf extracts PDF text.
   - SQLite holds the evidence store.
   - Python Decimal calculators do the maths.
   - The interface is Streamlit, plus an HTML office dashboard.
5. **Data sources:**
   - public annual and interim reports of 11 companies (6 UAE & GCC, 5 Global holdings), in English and Arabic
   - fictional client policies and a fictional tokenised property, for testing
6. **Shape:** 14 agents organised like a firm:
   - leadership: the CIO and the Chief Risk & Compliance Officer
   - the Coordinator, Saqr
   - the Filings Reader and the Fact Checker
   - five analysts
   - the Client Profile Specialist, the Token Verifier and the Wrapper Analyst
   - the Report Writer, which is not built yet
7. **Human approval points:**
   - spending the AI reading budget (100-page cap)
   - publishing an answer
   - a client's breach list
   - settling an evidence dispute between equal sources
   - The public demo records none of these.
8. **When unsure or it fails:**
   - A missing figure means a refusal that names it; missing is never treated as zero.
   - Sources that disagree go to a person.
   - Out-of-scope requests (insurers, other currencies, unknown companies) are refused, with a list of what SANAD can do.
   - A failed AI call stops with a clear error.
9. **Data handling:**
   - Only public filings and fictional clients are held.
   - Client data never reaches the AI, and a test enforces this.
   - Personal data is refused in notes.
   - Decisions go into a hash-chained log.
   - Real client data is refused until legal review (UAE PDPL).
10. **Cost per task:**
    - one page read: $0.07–0.11 (Anthropic list price)
    - one company per reporting period: $1–2
    - one goal run: $0
    - hosting: Streamlit Community Cloud, free for the demo
11. **Built and planned:**
    - **Built:**
      - company analysis
      - client review against 12 limits
      - token check
      - tax view
      - publish gate and refusals
      - approvals with roles
      - tamper-evident log
      - office dashboard
      - 844 tests
    - **Planned:**
      - Arabic/English Report Writer
      - real sign-in
      - licensed price data
      - reading token offering documents
      - insurers
      - 33 of 92 skills, each with its blocker listed
12. **Limitations:**
    - only 11 companies read
    - 4 wealth managers interviewed; none has yet run it on their own clients
    - only dirhams and US dollars
    - no OCR for scanned pages
    - roles are self-declared, with no real sign-in
    - on the public demo, the AI's reading is shown from its log, not run live
    - the tax view covers three investor profiles and is not tax advice
13. **Links:**
    - live app: https://sanad-uae.streamlit.app
    - test results: TESTING.md
    - safety: SAFETY.md
    - business case: BUSINESS.md
    - readiness: docs/READINESS.md
    - the demo and pitch video links go here once uploaded
