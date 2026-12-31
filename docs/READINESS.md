# Readiness checklists

Three lists: what is needed to **submit**, what is needed before a **pilot with a
real firm**, and what is needed before **charging anyone**. Each line says who
owns it. ⚖️ marks an item that needs a qualified legal, regulatory or tax
professional; nothing marked ⚖️ is settled by this repository.

## 1. Submission (by 4 Jan 2027)

| | Item | Owner | State |
|---|---|---|---|
| ☐ | Registration completed on the organiser's portal | Entrant | Check |
| ☐ | Full registration terms read, eligibility confirmed (see LEGAL.md › The competition) | Entrant | Check |
| ☐ | Live app shared publicly (Streamlit › Settings › Sharing) | Entrant | To do |
| ☐ | Two-minute demo video recorded for the deck's demo slide | Entrant | To do |
| ◐ | At least 5 customer conversations logged (VALIDATION.md promises 5) | Entrant | 4 wealth-manager interviews; 8 requests built |
| ☐ | Price question asked in the conversations or the survey | Entrant | To do |
| ☑ | Not-advice line on every app page and on every generated brief | Code | Done |
| ☑ | Demo banner on every page; decisions and logs locked on the public app | Code | Done |
| ☑ | Fictional client labelled as fictional in goals, approvals and the office | Code | Done |
| ☑ | External AI use disclosed on every page and on Trust & Safety | Code | Done |
| ☑ | Privacy notice on conversation logging and in the survey | Code | Done (contact address still a placeholder) |
| ☑ | Issuer PDFs kept out of the repository and any shared zip | Code | Done |
| ☑ | Tax classification marked as general information, with sources | Code | Done (Tax view; rules checked 30 Dec 2026) |
| ☑ | Every page renders without an error in demo mode, with banner and disclaimer | Code | Done (`tests/test_pages_render.py`) |
| ☑ | Colour contrast meets WCAG AA on text, status chips and focus rings; reduced motion respected | Code | Done |
| ☐ | Phone layout checked by eye on the live app after the next push | Entrant + code | To do |

## 2. Before a pilot with a real firm

| | Item | Owner |
|---|---|---|
| ☐ | Set `SANAD_PRIVACY_CONTACT` to a real inbox | Team |
| ☐ ⚖️ | Answer the six regulatory questions in LEGAL.md (SCA, DFSA, FSRA, innovation licence, tax output, data protection) | UAE lawyer |
| ☐ ⚖️ | Data processing agreement with the firm; PDPL or DIFC/ADGM data law basis for any client data | UAE lawyer |
| ☐ | Real sign-in through the firm's identity provider, replacing self-declared names and roles | Engineering |
| ☑ | Client store scoped by firm: one firm cannot list or open another's clients (`tests/test_clients.py`) | Engineering |
| ☐ | Firm scoping extended to the decision log and conversation log, which are still one file each | Engineering |
| ☐ | The client store still refuses non-fictional clients; lift that guard only after the two ⚖️ lines above | Engineering + lawyer |
| ☐ | Back-up and restore of `data/evidence` and the decision log, tested | Engineering |

## 3. Before charging anyone

| | Item | Owner |
|---|---|---|
| ☐ ⚖️ | Trademark search for "SANAD" in classes 9, 36 and 42; file or rename | IP adviser |
| ☐ ⚖️ | Move the model call from a personal subscription to Anthropic's API under its Commercial Terms. The code is ready: set `SANAD_MODEL_PROVIDER=anthropic-api` and install `anthropic`; the account and terms are the team's | Team + legal |
| ☐ ⚖️ | Terms of use of each issuer's investor-relations site and of the DFM feed, for commercial re-use | UAE lawyer |
| ☐ ⚖️ | Market-price licence before the blocked price skills are switched on | Team + data vendor |
| ☐ ⚖️ | Tax output reviewed by a registered tax agent; wording and scope confirmed | Tax adviser |
| ☐ | Dubai trade licence (also required to receive prize money) | Team |
| ☐ | Professional indemnity insurance quote | Team |
