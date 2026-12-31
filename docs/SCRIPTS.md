# Video scripts

The rules come from the official Submission Guide (Submit page, 35-page PDF):

- **Demo video:** at most **2 minutes**. A screen recording of the real, working agent, with
  **your face in a corner webcam overlay**, explaining as you go. It must show the
  **trigger, the agent's actions and the outcome**. Label sample data and any sped-up wait.
  Embed it in the deck on **slide 4**.
- **Pitch video:** at most **6 minutes in total** = the 2-minute demo video, played on slide 4,
  plus **4 minutes** of you presenting the deck. **Your face is visible the whole time.**
  English, 1080p, 16:9, clear audio. Upload as an **unlisted** YouTube, Vimeo or Canva link,
  then open it in a private window to check that judges can see it.
- Every number must come from your own work. Everything below does.

Speaking pace: about 140 words a minute. The demo script is about 280 words, as the guide
suggests; the pitch script is about 540 words.

---

## A. Demo video (2:00): record this first

**Set-up:**
- Open https://sanad-uae.streamlit.app in a fresh browser window at 1920×1080, zoom 100%.
- Close every other tab.
- Webcam overlay bottom-right. Use OBS, Loom, Canva or the Windows Clipchamp recorder.
- Before you press record, wake the app once: Streamlit sleeps when idle, and the first load takes about 30 seconds.

The beats and timings follow the guide's "120-second demo storyboard".

| Time | Screen (what you click) | What you say |
|---|---|---|
| **0:00–0:22**<br>User & problem | **Overview** | "I'm Kristhiha, and this is SANAD, for wealth managers in DIFC and ADGM. Before a client holds a company, someone must prove it suits them. Today an analyst reads 200-page reports by hand: four to seven hours for 45 pages, with no trail back to the page." |
| **0:22–0:46**<br>Agent at work | **Run a task** → *Review a client* → **Choose** → **Run the agents**. Let the steps appear, then open **Approvals**. | "One goal in: review client FATIMA, a fictional test client. The agents open her signed policy, look inside her funds and retest all twelve limits. Two are broken, two need watching, three are unknown, never assumed fine. Now it stops: a person must sign off. On this public demo, nothing is recorded." |
| **0:46–1:16**<br>How it works | **Run a task** → *Analyse a company* → **Dubai Islamic Bank**, with the question about room above the regulator's floors → **Run the agents**. Then **Companies** → Aldar → **Evidence** tab. | "Under the hood, the AI does one job: it reads filing pages. Code does every calculation. Here I ask about Dubai Islamic Bank's capital. The minimums aren't in any page we've read, so SANAD refuses, names the three missing figures and spends nothing. Every figure it does use shows its document, PDF page and printed page. Client data never reaches the AI." |
| **1:16–1:40**<br>Evidence | **Trust & Safety** → *Real vs demo · tests* → **Run the graded questions** | "We graded 25 questions: 11 to answer and 14 to refuse. SANAD gets all 25 right. Reading costs 7 to 11 cents a page, once; every answer after that is free. One thing that broke: the AI converted thousands to millions itself. Now units stay as printed and only code does the maths." |
| **1:40–1:52**<br>Why it wins | **Tax view** → *Sample global portfolio* | "Research tools cost about fifteen thousand dollars a seat and know nothing about the client. SANAD checks each holding against the client's own policy, and even flags how it's taxed, from about 2,500 dirhams a month for a whole firm. That price is our estimate." |
| **1:52–2:00**<br>Next & try it | Back to **Overview**, with the URL visible | "Built today: 14 agents and 11 companies. Next: pilots with three firms. Try it yourself at sanad-uae.streamlit.app." |

**On-screen labels (add in the editor):**
- "Sample client: fictional" during the client review.
- "Sped up" on any wait you cut.

---

## B. Pitch video (6:00): you on camera, presenting the deck

**Set-up:**
- Open `docs/deck/SANAD-deck.pptx` (a copy is on the Desktop as `SANAD-pitch-deck.pptx`).
- Record with Slide Show → Record → camera on, so your face stays in a corner throughout.
- Animations play by themselves; move on when you finish speaking. The words are also in each slide's notes.

| Slide | Time | What you say |
|---|---|---|
| Cover | 0:00–0:10 | "I'm Kristhiha Pasupathi. This is SANAD, Arabic for support and for a chain of evidence. It's a team of AI agents that proves every holding a UAE wealth manager puts in front of a client." |
| 1 · Business concept | 0:10–0:30 | "SANAD is a subscription for wealth managers in DIFC and ADGM. Its agents read company filings, check each holding against the policy the client signed, and stop anything they cannot prove. For example, an adviser asks whether a client is still inside her policy. SANAD rebuilds Aldar's debt ratio from four cited figures, retests twelve limits, and waits for a person to sign off." |
| 2 · Problem & solution | 0:30–0:50 | "Today an analyst reads 200-page reports by hand. Forty-five pages takes four to seven and a half hours, and no figure can be traced to its page. SANAD reads a page in 38 seconds, so the same work takes about thirty minutes, with every figure cited. And the DFSA is reviewing suitability at UAE firms right now." |
| 3 · Customers & market | 0:50–1:10 | "Our first customer is a boutique manager with about five advisers: the same duty as a private bank, and no research team. The adviser uses SANAD, the firm pays, and the managing partner decides. There are about 790 managers in DIFC and ADGM; we estimate 260 advise private clients. Let me show you the agent working." |
| 4 · Demo | 1:10–3:10 | **Play the 2-minute demo video.** Say nothing over it. |
| 5 · Architecture & safety | 3:10–3:30 | "The design is simple. The AI only reads and quotes pages. Code calculates. A publish gate blocks any figure without evidence, and a person approves everything. Client data never reaches the AI, and a test fails the build if it could." |
| 6 · Performance | 3:30–3:50 | "On real filings, 25 out of 25 graded questions were right, including 14 correct refusals. A page costs 7 to 11 cents to read, once. And here are four bugs we found on real filings, what we changed, and the retest." |
| 7 · User validation | 3:50–4:05 | "To be honest: we haven't interviewed advisers yet. Demand is visible in public data: the DFSA review, and AI suitability start-ups raising 12 and 21 million. Our survey is ready, and our target is ten conversations before the semi-finals." *(Update this line if you hold conversations before recording.)* |
| 8 · Differentiation | 4:05–4:25 | "Research tools cost fifteen to twenty-five thousand dollars a seat and know nothing about the client. Clerent, launched in DIFC this month, makes recommendations; SANAD never does, it checks evidence. Our edge compounds: each page is read once and reused for every client." |
| 9 · Revenue model | 4:25–4:45 | "Firms subscribe: 2,500 dirhams a month for a boutique, 6,500 for professional teams, enterprise from 25,000. These prices are hypotheses we'll test. AI costs under three percent of the fee. We break even at 12 boutique customers, or 22 in a bad year." |
| 10 · Go-to-market | 4:45–5:00 | "We start founder-led in DIFC and ADGM, through the SP Jain network and FinTech Hive events, with a free 60-day pilot. Compliance consultancies are our partners. The target is eleven paying firms by the end of 2027." |
| 11 · Roadmap | 5:00–5:15 | "Next quarter: real sign-in, commercial AI terms and three pilots. By the Grand Finale in May, one firm live on its own clients. Then a DIFC licence, and the GCC in 2028." |
| 12 · Founder & team | 5:15–5:35 | "I'm a Global MBA student at SP Jain and a former Deloitte Salesforce developer, and I built SANAD end to end. Next I need a wealth-management practitioner as an adviser, regulatory counsel and a second engineer." *(Add one true sentence on why this problem matters to you.)* |
| Thank you | 5:35–5:50 | "AI reads, code calculates, people decide. Scan the code to try SANAD yourself. We're looking for three DIFC or ADGM firms for a free pilot. Thank you." |

That leaves about 10 seconds of slack under the 6-minute limit. If you run long, shorten slides 8 and 10 first.

---

## Before you record: checklist

- [ ] Rehearse the demo clicks twice on the live app. Wake it first.
- [ ] Insert the finished demo MP4 into **slide 4**: Insert › Video › This Device, then fit it to the gold frame.
- [ ] Slide 12: add your photo and one true sentence about why this matters to you. If you have teammates, add them.
- [ ] Slide 7: if you hold any adviser conversations before recording, replace the "0" card with the count, roles, one quote and what you changed.
- [ ] Export both videos at 1080p MP4. Upload each one **unlisted**. Open each link in a private window to check.
- [ ] Portal: the app link (https://sanad-uae.streamlit.app), the deck with the video embedded, the 6-minute pitch link, and, optionally, a longer full demo.
- [ ] Have your answers to the portal's questions ready: the 12-section AI Agent Business Canvas and the 13-prompt Agent Card (see `docs/SUBMISSION-ANSWERS.md`).
