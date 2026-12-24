# Video scripts

Both videos must show you on camera: a webcam overlay in a corner of the
screen recording. Record the demo in the live app, not the office replay.
Practise to the clock. Spoken pace is about 130 words a minute.

---

## A. Demo video: 2 minutes, embedded in the deck

**Set up before recording:** the app open on tab ①, *Answer a question* selected, Aldar chosen. Browser zoom at 110%. Close everything else.

| Time | On screen | You say |
|---|---|---|
| 0:00–0:12 | Your face, the app title | "This is SANAD, a team of AI agents for UAE wealth managers. I'll give it three goals, live." |
| 0:12–0:35 | Press **Run the agents** on Aldar. Scroll slowly through the steps. | "Goal one: what can the evidence say about Aldar? The Coordinator tries every analysis against what has been read. The Debt Detective rebuilds net debt to EBITDA, 0.98 times, from four figures, each with its page. Risk & Compliance checks every number before it is allowed out. Then it stops and asks me." |
| 0:35–0:58 | Switch to **Dubai Islamic Bank**, choose the *room above the regulator's floors* question, run it. | "Now a question it can't answer. Instead of guessing, it names the three figures nobody has read, finds no page that would complete the answer, and the CIO declines to spend money on a reading that can't finish. A correct refusal." |
| 0:58–1:30 | **Review a client's portfolio.** Run it, then change one holding and run again. | "Goal two: a client review. FATIMA is invented. Her policy has twelve limits. Five are kept, two broken, two to watch, and three are unknown because the data isn't there, never assumed kept. I change one holding and the agents recompute everything." |
| 1:30–1:50 | **Check a tokenised property.** Run it. | "Goal three: a tokenised tower offered to her. The token claims 130 million, while the developer's audited accounts say 100. The exit it advertises takes one day; the measured exit took 95. Four breaches, before it reaches her." |
| 1:50–2:00 | Tab ③, the 25/25 score | "Twenty-five graded questions: eleven right answers and fourteen right refusals. AI reads, code calculates, people decide." |

---

## B. Pitch video: 6 minutes

**1. The problem (0:00–0:50)**
"A wealth manager in Dubai has to show that everything they put in front of a client is suitable and backed by evidence. In practice that means an analyst reading a 200-page annual report, a compliance officer re-checking the numbers, and someone comparing a spreadsheet against the policy the client signed, for every client, at every review. Boutique firms in DIFC and ADGM carry the same duty as a private bank, without the research team. Now tokenised property is arriving on top of that, with brochures that are claims, not evidence."

**2. What SANAD is (0:50–1:40)**
"SANAD is a team of fourteen agents organised like a real firm. You give it a goal. The Coordinator works out which steps the evidence can support. The Filings Reader, the only part that uses AI, reads the pages, and every figure it keeps must quote the page it came from. The analysts are code: they calculate, and they cannot invent. The Chief Risk & Compliance Officer holds the publish gate and does not report to the CIO, so the team whose work is blocked cannot overrule the block. Every run ends with a person's decision."

**3. Live proof (1:40–3:10)**
*(Show the demo video's three runs, or play them live.)*
"Here it answers a question about Aldar from four cited figures… here it refuses a question about Dubai Islamic Bank and says exactly what's missing… here it checks a client's whole portfolio against twelve limits… and here it catches a tokenised property claiming more than the audited accounts support."

**4. Why trust it (3:10–4:00)**
"Three things make it trustworthy. One: no figure is published unless it is in evidence or declared as derived from evidence. We test that by altering a single digit, and the gate blocks it. Two: client data never reaches the model; a test fails the build if any code that can call the model can also open the client store. Three: it refuses. Of our twenty-five graded questions, fourteen should be refused, and SANAD refuses all fourteen. A system that answered everything would have scored eleven."

**5. What we learned on real filings (4:00–4:40)**
"We ran it on real filings from Aldar, Dubai Islamic Bank and Emirates NBD. That exposed real failures. The model divided by a thousand on its own, and a model must never do arithmetic. Twenty-six 'conflicts' turned out to be two different banks. A press release rounding to one decimal was flagged as a contradiction. We fixed each one and locked it in with a test. We now have 656 tests, all passing."

**6. Business (4:40–5:30)**
"Reading costs roughly ten cents a page, and each page is read once; every later question is free. One company's results cost one to two dollars to read. Our first customers are DIFC and ADGM boutique managers and family offices. Our working price is AED 2,500 a month for a boutique: about half of one seat of a global research tool, and a fraction of one analyst's salary. It's a hypothesis we are testing with free 60-day pilots. We break even at twelve customers, then grow into Saudi Arabia, where Arabic filings and Sharia screens are our edge, and from there to the world. Our closest competitor is a governed AI platform for private wealth, reported to have launched in DIFC this month. Our difference: every figure is tied to a page, and SANAD refuses rather than estimates."

**7. Close (5:30–6:00)**
"What's not built yet: the Arabic and English report writer, reading token offering documents, and more issuers. Those are next. SANAD means 'support', and 'chain of evidence'. AI reads, code calculates, people decide. Thank you."

---

### Before recording, fill in or check

- [ ] The live demo link (README and the deck's last slide).
- [x] Clerent: confirmed (launched in DIFC around 7 Dec 2026; see BUSINESS.md source 12).
- [ ] DIFC's 592 and the 71% AI-adoption figure come from press reports: confirm on DIFC's and DFSA's own sites before quoting.
- [ ] Customer conversations: if anyone replies, add one line, with their permission: who (by role) and what they said.
