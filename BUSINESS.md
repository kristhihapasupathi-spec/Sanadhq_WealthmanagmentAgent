# Business model

Every outside figure below names its source (listed at the end). Figures we
estimated are marked **(estimate)**; prices we have not yet tested with
customers are marked **(hypothesis)**.

## 1. Why now

- **The regulator is looking at exactly this.** The DFSA, DIFC's financial regulator, is running a thematic review of suitability in 2026. A compliance-firm summary reports that many firms confused the client information gathered at onboarding with an actual suitability assessment [1]. SANAD produces that assessment, rule by rule, with evidence.
- **AI is already accepted.** In the DFSA's 2025 AI survey, 52% of DIFC firms used AI, up from 33% in 2024 [2]. Press reports of the 2026 survey give 71% [3], but we have not yet confirmed that figure against DFSA's own publication.
- **Tokenised property is arriving.** The Dubai Land Department projects tokenised real estate at AED 60bn by 2033, 7% of property transactions [4]. Its programme reached Phase II, with secondary-market resales, in February 2026 [5]. Every token offered to a client needs the same evidence check as any other holding.

## 2. Target customers

| Segment | How many | Why they buy | Buyer |
|---|---|---|---|
| **Wealth and asset managers in DIFC** | 592 firms (DIFC H1 2026, as reported) [6] | Same suitability duty as a private bank, without a research team; DFSA review under way | Managing partner, CIO or compliance officer |
| **Asset and fund managers in ADGM** | 199 firms (Q3 2026) [7] | Same, under ADGM's regulator | Same |
| **Family offices** | Not published as a single count. DIFC reports 1,408 family-business-related entities [8]; ADGM reports 27% growth in 2026 [7] | Concentrated local holdings; tokens now on offer | Head of the family office |
| **Later: private-bank advisory desks** | A handful of large buyers | Audit trail from figure to page | Head of advisory |

**Beachhead:** the roughly 790 DIFC and ADGM managers, starting with the smaller ones that have no in-house research. We assume, without verifying, that about a third of them advise private clients. That gives **about 260 firms (estimate)** in the first market.

## 3. Pricing

**Benchmark.** AlphaSense, the best-known AI research tool, does not publish prices. Contract-tracking sites put a typical seat at about **$15,000–$25,000 per user per year** [9], roughly AED 4,600–7,600 a month, for research alone: no client policy and no suitability checks.

**Our structure:** a flat monthly fee per firm, by number of advisers, so a small firm can afford the whole team. A free pilot leads into it.

| Plan | Price (hypothesis) | For | Includes |
|---|---|---|---|
| **Pilot** | Free for 60 days | Any firm | Their own policy rules, 10 issuers, up to 20 client reviews |
| **Boutique** | **AED 2,500 a month** | Up to 5 advisers | 25 issuers kept current; 40 client reviews a month; token checks |
| **Professional** | **AED 6,500 a month** | Up to 20 advisers | 75 issuers; unlimited reviews; Sharia screens; audit export |
| **Enterprise** | From **AED 25,000 a month** | Private banks | Private deployment; their own AI model account; custom rules |
| *Add-on* | AED 200 per extra issuer a year | Any plan | One more company read each reporting period |

**Why these numbers.** Boutique costs about **half of one AlphaSense seat** (AED 2,500 against about AED 4,600), yet covers the whole team and adds the suitability work. It also costs about **7–19% of one investment analyst's salary**: Dubai salaries run roughly AED 13,000–38,000 a month for entry to mid-level, by source [10][11]. The free pilot exists because no customer has yet told us what they would pay. Ten conversations will confirm or change these prices.

## 4. Operating costs

**AI cost per unit.** This is small because each page is read once and every later answer reuses the cited facts.

| Item | Cost |
|---|---|
| One page read (Opus 5.5 at $4 / $20 per million tokens, Anthropic list) | **$0.07–0.11** (estimate from measured characters) |
| One company, one reporting period (10–20 pages) | **$1–2** |
| A goal run: company question, client review, token check | **$0**: no AI calls |
| One Boutique customer (25 issuers × 4 reports a year) | **AED 31–61 a month**, under 3% of the fee |

**Year-1 operating budget (estimate).** These are planning assumptions, not quotes.

| Item | AED a year |
|---|---|
| Founder (deferred salary) | 0 |
| One engineer, from month 6 | 180,000 |
| Hosting, AI reading, monitoring | 25,000 |
| Licensed market-price data | 60,000 |
| Licence, legal, data-protection advice | 60,000 |
| Sales and events (DIFC / ADGM) | 35,000 |
| **Total** | **≈ 360,000 (≈ AED 30,000 a month)** |

**Break-even:** about **13 Boutique customers** (AED 30,000 a month ÷ about AED 2,340 gross margin each), or about 5 Professional.

## 5. Revenue and funding

| | Customers (estimate) | Annual recurring revenue |
|---|---|---|
| End 2027 | 8 Boutique + 3 Professional (+ pilots) | ≈ AED 0.47m |
| End 2028 | 30 Boutique + 12 Professional + 1 Enterprise | ≈ AED 2.1m |
| End 2029 | 70 Boutique + 30 Professional + 3 Enterprise, UAE and GCC | ≈ AED 5.3m |

**Funding path.**
1. **Now to mid-2027:** bootstrapped, plus any championship prize. Apply for a DIFC Innovation Licence, the licence Clerent holds [12], and the ADGM sandbox if a pilot needs regulated client data.
2. **After 5 paying customers:** a pre-seed round of about **USD 500k (estimate)**, for 18 months of runway: two engineers, licensed price data, and the Arabic-first Report Writer.
3. **Seed round** once GCC customers convert.

## 6. Growth: UAE, then GCC, then the world

| Phase | Market | Size | What it takes |
|---|---|---|---|
| **1 · 2027** | DIFC + ADGM | ~790 managers [6][7] | The product as it is, plus pilots |
| **2 · 2028** | Saudi Arabia, Bahrain, Qatar | Saudi Arabia: 215 licensed capital-market institutions, end 2025 [13] | **Arabic filings and Sharia screens**, already built and tested in SANAD, are the edge here |
| **3 · 2029+** | Global wealth managers | US: 16,544 SEC-registered advisers, end 2025 [14]; global wealth-management software ≈ USD 12bn by 2030, ~14% a year [15] | Reading English filings and global funds. The method is not UAE-specific: any PDF filing works |

**Global size check (estimate):** 5% of US registered advisers at USD 8,000 a year is about USD 6.6m a year, from the US alone.

## 7. Competitors

| | What it does | Where SANAD differs |
|---|---|---|
| **Clerent** (DIFC; launched around 7 Dec 2026; founded by a former Barclays private banker; DIFC Innovation Licence) [12] | Governed AI across the client lifecycle: prospecting, onboarding, portfolio insights, meeting prep, **investment recommendations**; audit trail | **The closest competitor.** Clerent automates the adviser's workflow and makes recommendations. SANAD checks the **evidence** behind each holding: every figure tied to a page, refusals when evidence is missing, and no recommendations. The two could sit side by side |
| **WealthAi** (London) [16] | AI compliance monitoring of client communications; its suitability agent is **not yet live**; expanding to Switzerland, Jersey and Italy, with no UAE plan announced | Reads the filings behind holdings; built for UAE regulators |
| **BridgeWise** (DIFC licence; $21m round with Emirates NBD taking part) [17] | AI stock ratings across ~90% of listed equities, in many languages including Arabic; may not give buy/sell recommendations in the UAE | Rates stocks for investors. SANAD checks a **client's** holdings against that client's signed policy, with the page behind every figure. A possible data partner, not a substitute |
| **Aveni** (UK; £12m raised 2026) [18] | Drafts suitability reports from adviser–client conversations | Writes the report from what was **said**. SANAD checks the **evidence** behind each holding in filings. UK-only today |
| **AlphaSense, Hebbia, Rogo** | AI research over filings; ~$15–25k per seat a year [9] | No client policy, no suitability, no refusals |
| **CUSP** | UAE robo-adviser for individual investors | SANAD serves the adviser |
| **Excel + an analyst** | Today's real competitor | Hours per client review and no audit trail |

## 7a. Why this has to be an agent

- **The inputs are unstructured.** Filings are long PDFs, some bilingual (Arabic and English), with no common format. Rules software cannot read them. An AI reader can, if every figure it reports is checked against the page.
- **The path changes with each company.** Which analyses a company's filings can support is found by trying, not assumed. The Coordinator tries each analysis against the evidence, sends answerable ones to the analyst, and for gaps plans which pages would close them. It **asks before spending** reading budget. A fixed workflow cannot do that.
- **It takes actions and hands off.** It reads, checks quotes, calculates, flags policy breaches, withholds unsupported answers and escalates conflicts to a person. That is a team of agents with tools and a human-approval step, not one chat reply.
- **A chatbot is the wrong tool.** A general chatbot answers even when the evidence is missing. SANAD refuses: 14 of 14 trick questions were refused correctly.

## 7b. Defensibility: what is hard to copy

1. **Evidence that compounds.** Each page is read once, then reused for every client and question at zero AI cost. The store already holds 2,777 cited facts from 17 documents. A newcomer must pay to read all of it again, and every reporting season widens the gap.
2. **A verification method, not a prompt.** Quote-to-page checking, a publish gate, honest refusals, conflict escalation and 25 graded questions run on every change (675 automated tests). Competitors that generate text without this cannot easily retrofit it.
3. **UAE-specific depth.** Arabic and English filings cross-checked, Sharia screens, sukuk and AT1 analysis, tokenised-property checks, AED and USD kept separate. A global tool has little reason to build this; a local one starts from zero.
4. **A track record that cannot be backdated.** Four real FY2026 forecasts were frozen on 9 Dec 2026 and will be scored against results (about Feb 2027). Each season adds to a public, verifiable record.
5. **Built for the regulator.** The client-data boundary is enforced by a test, every human decision is logged with name, role and reason, and the AI model never decides. This shortens a compliance team's procurement review, and the decision history stays with the firm in SANAD, which creates switching cost.
6. **Low cost to serve.** AI is used only to read. Answers are code, so prices can undercut research seats and still keep a high margin (below).

## 7c. Unit economics (estimates)

| | Boutique | Professional |
|---|---|---|
| Price a month | AED 2,500 | AED 6,500 |
| AI reading cost a month | AED 31–61 (§4) | about AED 90–180 (3× the issuers) |
| Hosting and support share a month | about AED 100 | about AED 250 |
| **Gross margin** | **about 93–95%** | **about 90–95%** |
| Customer acquisition cost | about AED 3,200 (year-1 sales budget AED 35,000 ÷ 11 customers) | same |
| **Payback** | **about 1.4 months** of gross margin | under 1 month |

**Worst case.** If prices must fall 40% and only half the customers convert, the end-2028 recurring revenue is about **AED 0.63m** instead of AED 2.1m, and break-even moves to about **22 Boutique customers**. That is still under 3% of the roughly 790 DIFC and ADGM managers. The year-1 budget does not depend on revenue: the founder's salary is deferred, plus any prize.

## 7d. How we reach customers

1. **Direct, founder-led** in DIFC and ADGM: SP Jain and alumni networks, Abu Dhabi Finance Week, DIFC FinTech Hive events. Lead with the free 60-day pilot on one anonymised client policy.
2. **Compliance consultancies as channel partners.** Firms that help wealth managers answer the DFSA suitability review reach exactly our buyers, and SANAD gives them evidence to show.
3. **Data and platform partners later.** Custodians, platforms and research providers such as BridgeWise. SANAD adds the client-policy and evidence layer to what they already sell.

**Licensing.** SANAD gives no advice or recommendations, so the starting point is a **DIFC Innovation Licence** (reported subsidised fee of about USD 1,500 a year [19]). If a pilot needs regulated activity, the DFSA Innovation Testing Licence application fee is **USD 5,000** [20]. To be confirmed with the regulator and a lawyer before applying.

## 8. Risks, and what we do about them

| Risk | Response |
|---|---|
| Clients mostly hold global assets | Started: SANAD now answers in US dollars from US 10-K filings, never converting currencies. Apple, Microsoft, NVIDIA, Amazon and Alphabet were read on 24 Dec 2026 (16 pages, about US$1–2 of model use at list price, at the measured US$0.07–0.11 a page). Next: the top 50 global holdings |
| Advisers will not trust AI with suitability | SANAD never recommends; it shows evidence and breaches, and a person decides |
| UAE data-protection law (PDPL) and data residency | Client data never reaches the model (enforced by a test); private deployment for banks |
| Clerent or a global platform adds evidence checks | Move fast in the UAE niche: Arabic filings, Sharia screens, tokenised property |
| Price is wrong | Free pilots first; prices set after ten conversations |

## Sources

1. Waystone Compliance, *DFSA Suitability Thematic Review 2026: Key Implications for Authorised Firms*. https://compliance.waystone.com/wp-content/uploads/2026/02/WCS_DFSA-Suitability-Thematic-Review-2026_Key-Implications-for-Authorised-Firms.pdf
2. DFSA, *AI Survey 2025*. https://www.dfsa.ae/news/new-dfsa-ai-survey-generative-ai-adoption-has-nearly-tripled-within-difc-last-12-months-governance-continues-develop
3. Middle East AI News, *AI use at DIFC firms hits 71%*. https://www.middleeastainews.com/p/ai-use-at-difc-firms-hits-71-doubling (press report; check against DFSA)
4. Dubai Land Department, *Pilot phase of the Real Estate Tokenisation Project*. https://dubailand.gov.ae/en/news-media/dubai-land-department-launches-pilot-phase-of-the-real-estate-tokenisation-project
5. Phase II and resale from 20 Feb 2026, as reported in search coverage of DLD announcements; check against DLD before quoting.
6. Atlas Corp, *How many family offices are registered in DIFC?*, citing DIFC H1 2026 results (592 wealth and asset management firms). https://www.atlascorp.ae/blog/difc-family-office-numbers-2026/ (check against DIFC's own release)
7. WAM, *ADFW 2026 sets new record…* (199 asset and fund managers; family offices +27%). https://www.wam.ae/en/article/c3vp075-adfw-2026-sets-new-record-top-international-firms
8. Institutional Investor, *A record number of family-related businesses have moved to Dubai*. https://www.institutionalinvestor.com/article/record-number-family-related-businesses-have-moved-dubai
9. Vendr, AlphaSense pricing (median $18,375 a year); CostBench ($15k–$30k per seat). https://www.vendr.com/marketplace/alphasense · https://costbench.com/software/financial-data-terminals/alphasense
10. Naukrigulf, Equity Research Analyst salary in Dubai (average AED 13,044 a month). https://www.naukrigulf.com/salaries/equity-research-analyst-salary-in-dubai
11. Edoxi (Apr 2026), Dubai finance salary tiers (mid-level AED 28,000–38,000 a month). https://www.edoxi.com/studyhub-detail/financial-modeling-analyst-salary-dubai
12. Zawya, *Former Barclays private banker launches Clerent in DIFC*. https://www.zawya.com/en/press-release/former-barclays-private-banker-launches-clerent-in-difc-2826052
13. Capital Market Authority (Saudi Arabia), *2025 annual report* (215 licensed institutions). https://cma.gov.sa/en/MediaCenter/PR/Pages/CMA_2025_REPORT.aspx
14. IAA and Comply, *2026 Investment Adviser Industry Snapshot* (16,544 SEC-registered advisers). https://www.investmentadviser.org/iaatoday/press-release/2026-investment-adviser-industry-snapshot-shows-continued-growth-in-demand-for-adviser-services/
15. Grand View Research, *Wealth Management Software Market* (USD 12.07bn by 2030, 14.0% a year). https://grandviewresearch.com/industry-analysis/wealth-management-software-market
16. FinTech Global, *WealthAi launches AI platform for independent advisers*. https://fintech.global/2026/09/03/wealthai-launches-ai-platform-for-independent-advisers/
17. Bloomberg Law, *AI Stock-Analytics Chatbot BridgeWise Expands Into Dubai*. https://news.bloomberglaw.com/artificial-intelligence/ai-stock-analytics-chatbot-bridgewise-expands-into-dubai
18. Dealroom, Aveni (£12m round, June 2026). https://dealroom.co/companies/aveni/
19. Kayrouz & Associates, *Regulatory sandbox and innovation testing licence, DIFC and ADGM 2026*. https://www.kayrouzandassociates.com/insights/regulatory-sandbox-innovation-testing-licence-difc-adgm-2026
20. DFSA, *Request for Innovation Testing Licence* (service fee). https://services.dfsa.ae/services/crypto-and-innovation-innovation/request-for-Innovation-testing-license
