# Problem validation and measured impact

Three kinds of evidence, kept apart on purpose:

1. **Public evidence** that the problem is real, costly and already being paid for, with a source for each claim.
2. **SANAD's own measurements**, computed from its records. The app's **Impact** page recomputes them on every load.
3. **Customer conversations** with real UAE advisers and compliance staff. They are logged in the app and counted honestly. **The count started at zero on 24 Dec 2026**, and nothing here is invented.

## 1. The problem

**Who is affected.** UAE wealth managers, private-bank advisers and family offices must show that each recommendation suits the client: the client's signed policy, risk limits and the evidence behind each holding. Their clients are affected too, if an unsuitable product gets through.

**Why now: the regulator is examining exactly this.** The DFSA opened a thematic review of suitability by Dear SEO letter on 28 Nov 2025; the firm survey closed on 9 Feb 2026. Earlier DFSA reviews found suitability documentation that was often weak, with some files showing no evidence of an assessment at all, and suitability regimes driven more by the product than by the client's needs [1].

**What it costs today.** No UAE survey exists, so the nearest evidence is from the UK, where the duty is similar:
- In an AdvisoryAI survey of more than 150 UK advisers (Oct 2025), **71.9% spend one to seven hours on a single suitability report**. Only 13.7% finish one in under an hour [2].
- In 2019 research by Wealth Wizards, advisers without full technology spent **20 hours** on the end-to-end advice process; with it automated, an average of **7 hours per client** [3]. It is older, but the pattern is the same.

**Evidence of demand: buyers and investors are already paying.**

| Signal | What it shows |
|---|---|
| **Aveni** (UK) raised **£12m** in 2026 [4]. Its suitability-report drafting is in use at UK wealth firms. Customer case studies report suitability-report time cut by 75% (BRI Wealth) and 87% (Lonsdale Services) [5] | Firms pay for AI on suitability work (vendor-reported figures) |
| **BridgeWise** got a DIFC licence and raised **$21m**, with **Emirates NBD** taking part [6] | A major UAE bank has invested in AI investment research |
| **Clerent** launched in DIFC in Dec 2026 under an Innovation Licence, as AI for regulated private wealth with suitability built in [7] | Same market, same year: the need is recognised locally |
| **WealthAi** (London) lists a Suitability Monitoring Agent as in development [8] | Competitors see suitability as the next step |
| **71%** of DIFC firms used AI in 2026, up from 33% in 2024 (DFSA survey, as reported) [9]. Under 20% of firms use AI inside compliance (ACA Group 2026) [10] | Firms are ready for AI, but the compliance gap is open |

**A growing client base.** About 9,800 millionaires were projected to move to the UAE in 2025, with about $63bn of investable assets [11]. The UAE is home to about 183,000 dollar millionaires [12]. Each new client is a new suitability file.

## 2. What SANAD measurably does

These figures were measured on 24 Dec 2026 from SANAD's own records. The Impact page recomputes them on every load.

| Measure | Result | How it is measured |
|---|---|---|
| Cited facts in the evidence store | **2,777**, each with document, page and quote | Count of the facts table |
| AI pages read | **67** of a hard cap of 100, about 41 facts a page | Page ledger, charged before each call |
| Companies / documents | 11 companies, 17 documents, UAE and US | Evidence store |
| Agent runs logged | **30**: 24 company questions, 3 client reviews, 3 token checks | Run log |
| Slowest run, once filings are read | **0.66 seconds**. Answers are code over cited facts, with no AI call | Step timings in the run log |
| Graded questions | **25 / 25** correct: 11 answers, 14 refusals | `python -m sanad eval`, also run from the Trust & Safety page |
| Errors stopped before reaching a person | **2** answers withheld by the publish gate. **2** conflicting Microsoft figures sent to a person rather than guessed | Run log; evidence store |
| Client data sent to the AI | **None**: enforced by `tests/test_data_boundary.py` | Automated test |
| Forecast method, hold-out test | **6.2%** median miss on 70 cited figures, against **17.5%** for "same as last year"; 38 of 70 within 10% (20 for the baseline). It does worse on NVIDIA (47.6% against 36.2%), where growth slowed | `python -m sanad backtest`; App › Impact › Measured. A test on figures as later reported, not past predictions |
| AI cost per page | about **$0.07–0.11** at list price; a goal run costs $0 | BUSINESS.md §4 |

**Estimated benefit (an estimate, not a measurement).** Take a boutique firm with 40 client reviews a month and assume one hour of evidence gathering per review (the low end of the UK range). That is 40 hours a month. At the average Dubai research-analyst salary of AED 13,044 a month [13], about 170 working hours, those hours are worth about AED 3,000 a month, against a price of AED 2,500. At the survey's upper range the value is several times the price. The Impact page has a calculator for a firm's own numbers. A person still reviews and signs off every result.

## 3. Customer validation: plan and status

**Status on 31 Dec 2026: 4 interviews with wealth managers.** What they asked for, and what we changed, is in `docs/validation/interview-feedback.json` and in the app (Impact › Customer conversations). All eight requests are built. Pain ratings, pilot interest and price reactions were not recorded for these four, so none are claimed; the next conversations are logged in full in the app.

| Step | Target | Where it is recorded |
|---|---|---|
| Conversations with RMs, IFAs, compliance officers and family offices | **10** before the semi-final, 5 before submission | App › Impact › Customer conversations |
| "Pain today" rating | Average 3.5 / 5 or more confirms the problem | Same |
| Agree to a free 60-day pilot | 3 firms | Same |
| Price test: "AED 2,500 a month for up to 5 advisers is…" | Most say Fair or Cheap. If most say Too high, reprice | Same |
| Pilot on a firm's own (anonymised) policy | 1 firm before the Grand Final | Client review run in the app |

The interview guide and outreach message are in `docs/validation/interview-guide.md`. A two-minute anonymous survey (`docs/validation/survey.md`) reaches more people; **survey replies are reported separately from conversations**, because a tick-box answer is weaker evidence than a call. A one-page pilot offer (`docs/validation/SANAD-pilot-offer.pdf`) is sent to anyone who says yes. Logs store no names, only role and firm type. A quote is stored only when the person agrees.

**What would prove us wrong.** If advisers say suitability evidence takes minutes rather than hours, or that a compliance team already covers it, the problem is smaller than we think. We would then lead with the token and sukuk checks instead.

## Sources

1. Waystone Compliance, *DFSA Suitability Thematic Review 2026: Key Implications for Authorised Firms*. https://compliance.waystone.com/dfsa-suitability-thematic-review-2026-key-implications-for-authorised-firms/
2. Professional Adviser, *Firms spending up to seven hours on a single suitability report* (AdvisoryAI survey). https://www.professionaladviser.com/news/4519819/occasional-bottleneck-firms-spending-seven-hours-single-suitability-report
3. Professional Adviser, *Advisers lose 43 days a year by not embracing IT* (Wealth Wizards, June 2019). https://www.professionaladviser.com/news/3077464/advisers-losing-days-implementing-technology-wealth-wizards
4. Dealroom, Aveni. https://dealroom.co/companies/aveni/
5. FinTech Global, *BRI Wealth cuts report times by 75% with Aveni AI*. https://fintech.global/2026/11/04/bri-wealth-cuts-report-times-by-75-with-aveni-ai/ · Aveni, Lonsdale Services case study. https://aveni.ai/blog/lonsdale-services-boosts-efficiency-with-avenis-ai-saving-time-for-advisers-and-customers/
6. Bloomberg Law, *AI Stock-Analytics Chatbot BridgeWise Expands Into Dubai*. https://news.bloomberglaw.com/artificial-intelligence/ai-stock-analytics-chatbot-bridgewise-expands-into-dubai · Finextra. https://www.finextra.com/pressarticle/105381/ai-investment-intelligence-firm-bridgewise-secures-difc-licence
7. International Finance, *Clerent launches AI wealthtech platform for regulated private wealth management*. https://internationalfinance.com/wealth-management/clerent-launches-ai-wealthtech-platform-for-regulated-private-wealth-management/
8. IFA Magazine, *WealthAi launches AI-powered compliance solution for wealth managers*. https://ifamagazine.com/wealthai-launches-ai-powered-compliance-solution-for-wealth-managers/
9. Middle East AI News, *AI use at DIFC firms hits 71%*. https://www.middleeastainews.com/p/ai-use-at-difc-firms-hits-71-doubling (press report; check against DFSA)
10. Neurons Lab, citing ACA Group 2026. https://neurons-lab.com/articles/best-ai-powered-compliance-solutions-for-wealth-and-asset-management-firms/
11. Business Standard, *9,800 millionaires to move to UAE in 2025* (Henley & Partners). https://www.business-standard.com/amp/immigration/9800-millionaires-to-move-to-uae-in-2025-india-to-lose-3500-usa-uk-125062500755_1.html
12. Gulf News, *Nearly 1 million new millionaires created in 2025, UBS says*. https://gulfnews.com/amp/story/business%2Fmarkets%2Fnearly-1-million-new-millionaires-created-in-2025-ubs-says-1.500591623
13. Naukrigulf, Equity Research Analyst salary in Dubai. https://www.naukrigulf.com/salaries/equity-research-analyst-salary-in-dubai
