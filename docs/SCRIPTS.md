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
suggests; the pitch script is about 510 words.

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
| Cover | 0:00–0:12 | "I'm Kristhiha Pasupathi. This is SANAD, Arabic for support and for a chain of evidence: AI agents that prove every holding a UAE wealth manager shows a client." |
| 1 · Business concept | 0:12–0:35 | "SANAD is a subscription for wealth managers in DIFC and ADGM. Its agents read company filings, check each holding against the policy the client signed, and stop anything they can't prove. Here, it rebuilds Aldar's debt ratio from four cited figures, retests twelve limits, and waits for a person to sign off." |
| 2 · Problem & solution | 0:35–0:57 | "Today an analyst reads 200-page reports by hand: four to seven and a half hours for 45 pages, with no trail to the page. SANAD reads a page in 38 seconds, so the same work takes about thirty minutes, every figure cited. And the DFSA is reviewing suitability right now." |
| 3 · Customers & market | 0:57–1:15 | "Our first customer is a five-adviser boutique: a private bank's duty, no research team. Advisers use it, the firm pays, the managing partner decides. About 790 managers in DIFC and ADGM; we assume 260 advise private clients. Let me show you." |
| 4 · Demo | 1:15–3:15 | **Play the 2-minute demo video.** Say nothing over it. |
| 5 · Architecture & safety | 3:15–3:35 | "The Coordinator decides what to do: answer from stored evidence, ask to read a page, or refuse. The AI only reads and quotes pages; code calculates; a publish gate blocks anything unproven, and a person approves. Client data never reaches the AI." |
| 6 · Performance | 3:35–3:57 | "On real filings, 25 of 25 graded questions were right, including 14 correct refusals. Forty-five pages take about thirty minutes instead of hours, at 7 to 11 cents a page, read once. And here are four bugs real filings exposed, and how we fixed them." |
| 7 · User validation | 3:57–4:16 | "We interviewed four wealth managers. They asked for readable figures, the exact page behind each number, tax treatment, and clear approvals. All eight requests are built. Pilot interest and price are not tested yet; that's our next ten conversations." |
| 8 · Differentiation | 4:16–4:34 | "Research tools cost fifteen to twenty-five thousand dollars a seat and know nothing about the client. Clerent recommends; SANAD never does, it proves. And our evidence compounds: each page is read once and reused for every client." |
| 9 · Revenue model | 4:34–4:52 | "Firms subscribe from 2,500 dirhams a month; prices are hypotheses we'll test. AI and hosting stay under seven percent of the fee, and margin grows as each page read serves more customers. Break-even is 12 boutiques." |
| 10 · Go-to-market | 4:52–5:05 | "We start founder-led in DIFC and ADGM, with a free 60-day pilot, and compliance consultancies as partners. Target: eleven paying firms by the end of 2027." |
| 11 · Roadmap | 5:05–5:18 | "Next quarter: real sign-in and three pilots. By the Grand Finale, one firm live on its own clients. Then the DIFC licence, eleven paying firms, and the GCC in 2028." |
| 12 · Founder & team | 5:18–5:40 | "I'm a Global MBA student at SP Jain and a former Deloitte developer. I built enterprise systems where every change had to be traceable, and SANAD brings that proof to wealth advice. Next I need an industry adviser, regulatory counsel and a second engineer. *(Add one true sentence of your own on why this problem matters to you.)*" |
| Thank you | 5:40–5:52 | "AI reads, code calculates, people decide. Scan the code to try SANAD. We're looking for three DIFC or ADGM firms for a free pilot. Thank you." |

About 510 spoken words, around 125 a minute. That is a calm pace with 8 seconds to spare under 6:00. Add your personal sentence on slide 12 and you will still fit.

---

## Before you record: checklist

- [ ] Rehearse the demo clicks twice on the live app. Wake it first.
- [ ] Insert the finished demo MP4 into **slide 4**: Insert › Video › This Device, then fit it to the gold frame.
- [ ] Slide 12 (founder): your photo, a "Why me" line and a vision are in. Replace "Why me" with your own true reason if it differs, and add teammates if you have any. Slide 14 shows your email; add a phone number or LinkedIn if you want judges to have them.
- [ ] Slide 7 shows the 4 wealth-manager interviews and the 8 changes they led to. If you hold more before recording, update the number.
- [ ] Export both videos at 1080p MP4. Upload each one **unlisted**. Open each link in a private window to check.
- [ ] Portal: the app link (https://sanad-uae.streamlit.app), the deck with the video embedded, the 6-minute pitch link, and, optionally, a longer full demo.
- [ ] Have your answers to the portal's questions ready: the 12-section AI Agent Business Canvas and the 13-prompt Agent Card (see `docs/SUBMISSION-ANSWERS.md`).
