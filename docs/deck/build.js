const pptxgen = require("pptxgenjs");
const { applyTheme } = require("C:/Users/Kristhiha Pasupathi/.claude/skills/synced/99bcaec0-6d8c-45ef-bff1-6d8a808cf589_8c7b3461-d8d8-45a6-91ce-d499f0635469/pptx/scripts/apply_theme.js");

const BG = "0B0F14", PANEL = "151B23", PANEL2 = "1C2430", GOLD = "E3B04B", INK = "ECE7DC", MUTED = "9AA3AE",
  GREEN = "8FE3A2", RED = "FF9B9B", BLUE = "9CC8F7", PINK = "F6A9C9";
const THEME = { name: "SANAD", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: BG, lt1: INK, dk2: PANEL, lt2: MUTED, accent1: GOLD, accent2: GREEN, accent3: RED,
    accent4: BLUE, accent5: PINK, accent6: "6B7280", hlink: BLUE, folHlink: MUTED } };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: "Cambria", bodyFontFace: "Calibri" };
pres.title = "SANAD - AI agents for UAE wealth managers";

pres.defineSlideMaster({ title: "SANAD Title", background: { color: BG },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.2, w: 11.7, h: 1.4,
    fontSize: 60, bold: true, color: INK, fontFace: "Cambria", align: "left" }, text: "" } }] });
pres.defineSlideMaster({ title: "SANAD Content", background: { color: BG },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9,
      fontSize: 34, bold: true, color: INK, fontFace: "Cambria", valign: "middle" }, text: "" } },
    { text: { text: "SANAD · AI reads · code calculates · people decide", options: { x: 0.6, y: 7.0, w: 8, h: 0.3,
      fontSize: 10, color: MUTED, fontFace: "Calibri", isTextBox: true, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: MUTED, align: "right" } });

let sec = "";
function slide(title, section, notes, master = "SANAD Content") {
  if (section !== sec) { pres.addSection({ title: section }); sec = section; }
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}
const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontFace: "Calibri", color: INK, margin: 0, valign: "top" }, o));
function card(s, x, y, w, h, head, body, col = GOLD, name = "", size = 14) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: PANEL }, line: { color: PANEL2, width: 1 }, rectRadius: 0.12, objectName: name || head });
  T(s, head, { x: x + 0.25, y: y + 0.22, w: w - 0.5, h: 0.45, fontSize: 18, bold: true, color: col });
  if (body) T(s, body, { x: x + 0.25, y: y + 0.75, w: w - 0.5, h: h - 0.95, fontSize: size, color: INK });
}
function stat(s, x, y, w, big, label, col = GOLD) {
  T(s, big, { x, y, w, h: 0.95, fontSize: 48, bold: true, color: col, fontFace: "Cambria" });
  T(s, label, { x, y: y + 1.0, w, h: 0.9, fontSize: 14, color: MUTED });
}
const dot = (s, x, y, col) => s.addShape(pres.shapes.OVAL, { x, y, w: 0.22, h: 0.22, fill: { color: col }, line: { color: col } });

// 1 ── Title
{ const s = slide("SANAD · سند", "Opening",
  "SANAD means 'support' and 'chain of evidence'. One line: a team of AI agents that does the evidence work behind every holding a UAE wealth manager puts in front of a client.", "SANAD Title");
  T(s, "A team of AI agents for UAE wealth managers", { x: 0.8, y: 3.7, w: 11.7, h: 0.6, fontSize: 26, color: INK });
  T(s, "AI reads · code calculates · people decide", { x: 0.8, y: 4.45, w: 11.7, h: 0.5, fontSize: 20, italic: true, color: GOLD });
  T(s, "Create AI Agents Championship · Dubai · Submission, January 2027", { x: 0.8, y: 6.5, w: 11.7, h: 0.4, fontSize: 14, color: MUTED }); }

// 2 ── Problem
{ const s = slide("Every holding shown to a client must be suitable and backed by evidence", "The problem",
  "The duty is the same for a 5-person DIFC boutique as for a private bank. The boutique has no research team.");
  card(s, 0.6, 1.6, 3.85, 3.2, "200-page reports", "An analyst reads annual reports by hand to find a handful of figures, for every company a client holds.", GOLD, "", 18);
  card(s, 4.74, 1.6, 3.85, 3.2, "Numbers re-checked", "Compliance re-checks each figure before it reaches a client. There is no trail from figure to page.", GOLD, "", 18);
  card(s, 8.88, 1.6, 3.85, 3.2, "Policy vs spreadsheet", "Each review compares holdings with the limits the client signed, one spreadsheet at a time.", GOLD, "", 18);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 5.15, w: 12.13, h: 1.35, fill: { color: PANEL2 }, line: { color: PANEL2 }, rectRadius: 0.12, objectName: "token callout" });
  T(s, [{ text: "Now tokenised property is arriving.  ", options: { bold: true, color: GOLD } },
        { text: "Its brochures are claims, not evidence, and someone has to check them against the developer's audited accounts before a client buys.", options: { color: INK } }],
    { x: 0.9, y: 5.35, w: 11.6, h: 1.0, fontSize: 17, valign: "middle" }); }

// 2b ── Evidence of demand
{ const s = slide("The problem is real, and buyers already pay to fix it", "The problem",
  "Sources: Waystone on the DFSA suitability review (Dear SEO letter 28 Nov 2025); AdvisoryAI survey of 150+ UK advisers, Oct 2025 (Professional Adviser); Dealroom (Aveni £12m, June 2026); Bloomberg Law (BridgeWise $21m, Emirates NBD participating); DFSA AI survey as reported (71%); ACA Group 2026 via Neurons Lab (<20%). UK figures are used where no UAE survey exists. Full list: VALIDATION.md. UPDATE the bottom line with your real conversation count and one quote once you have them.");
  stat(s, 0.6, 1.5, 2.9, "2026", "the DFSA is reviewing suitability at UAE firms right now");
  stat(s, 3.65, 1.5, 2.9, "72%", "of advisers spend 1–7 hours on one suitability report (UK survey)");
  stat(s, 6.7, 1.5, 2.9, "£12m", "raised by Aveni for AI suitability; BridgeWise raised $21m with Emirates NBD", GREEN);
  stat(s, 9.75, 1.5, 3.0, "<20%", "of firms use AI inside compliance, while 71% of DIFC firms use AI", BLUE);
  card(s, 0.6, 3.75, 6.0, 2.6, "Who is affected", "Advisers and compliance officers who must prove each holding suits the client, and the clients themselves when an unsuitable product slips through.", GOLD, "", 16);
  card(s, 6.73, 3.75, 6.0, 2.6, "Measured in SANAD", "2,777 cited facts from 67 AI-read pages · every agent run under 1 second · 4 errors stopped before reaching a person · 25/25 graded questions", GREEN, "", 16);
  T(s, "Customer conversations are logged in the app's Impact page: role and firm only, never names. Target: 10 before the semi-final.", { x: 0.6, y: 6.5, w: 12.1, h: 0.4, fontSize: 13, color: MUTED }); }

// 3 ── Customers
{ const s = slide("Who it is for: firms with the duty but without the research team", "The problem",
  "Sources: DIFC H1 2026 results as reported (592); ADGM Q3 2026 (199); DLD tokenisation forecast. Also: the DFSA is running a suitability thematic review in 2026. Full sources in BUSINESS.md.");
  stat(s, 0.6, 1.7, 3.6, "~790", "wealth and asset managers in DIFC (592) and ADGM (199), 2026");
  stat(s, 0.6, 4.0, 3.6, "AED 60bn", "tokenised Dubai property by 2033 (Dubai Land Department forecast)");
  card(s, 4.6, 1.6, 8.13, 1.5, "1 · Boutique managers in DIFC and ADGM", "First target. Full suitability duty, no in-house research. Buyer: managing partner or CIO.");
  card(s, 4.6, 3.3, 8.13, 1.5, "2 · Single- and multi-family offices", "Concentrated local holdings, and real-estate tokens now on offer. Buyer: head of the family office.");
  card(s, 4.6, 5.0, 8.13, 1.5, "3 · Private banks' advisory desks (later)", "Volume of client reviews, and an audit trail a regulator can follow. Buyer: head of advisory."); }

// 4 ── How it works
{ const s = slide("One goal in, a cited result out, and a person decides", "The agent",
  "This is the guide's definition of an agent: receive a goal, determine steps, use tools and data, take action, return a result.");
  const steps = [["Goal", "Company question, client review or token check", INK],
    ["Plan", "Coordinator Saqr finds what the evidence can answer; the CIO weighs the cost", GOLD],
    ["Read", "Filings Reader: the only AI step. Every fact quotes its page", BLUE],
    ["Calculate", "Analysts are code: ratios, limits, fee stacks. They cannot invent", GREEN],
    ["Gate", "Risk & Compliance blocks any figure not in evidence", RED],
    ["You decide", "Approve, send back, or approve a reading", GOLD]];
  const w = 1.85, gap = 0.208;
  steps.forEach(([h, b, c], i) => {
    const x = 0.6 + i * (w + gap);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.0, w, h: 3.6, fill: { color: PANEL }, line: { color: c, width: 1.5 }, rectRadius: 0.12, objectName: "step " + h });
    T(s, String(i + 1), { x: x + 0.2, y: 2.2, w: 0.6, h: 0.6, fontSize: 30, bold: true, color: c, fontFace: "Cambria" });
    T(s, h, { x: x + 0.2, y: 2.9, w: w - 0.4, h: 0.5, fontSize: 18, bold: true, color: c });
    T(s, b, { x: x + 0.2, y: 3.45, w: w - 0.35, h: 2.0, fontSize: 14, color: INK });
    if (i < steps.length - 1) s.addShape(pres.shapes.RIGHT_TRIANGLE, { x: x + w + 0.04, y: 3.7, w: 0.13, h: 0.2, fill: { color: MUTED }, line: { color: MUTED }, rotate: 90 });
  });
  T(s, "Every step is logged with its agent, reason, tool, result and timing. Refusing is a valid result.", { x: 0.6, y: 6.0, w: 12.1, h: 0.5, fontSize: 16, italic: true, color: MUTED }); }

// 5 ── Agent card
{ const s = slide("Fourteen agents, organised like a real firm", "The agent",
  "Risk & Compliance holds publish authority and does not report to the CIO, so the side whose work is blocked cannot overrule the block. The Report Writer is not built yet.");
  const groups = [
    ["Leadership", GOLD, ["Chief Investment Officer", "Chief Risk & Compliance Officer"]],
    ["Coordination", BLUE, ["Coordinator · Saqr"]],
    ["Evidence", BLUE, ["Filings Reader (AI)", "Fact Checker"]],
    ["Analysts", GREEN, ["Business Health Checker", "Debt & Sukuk Detective", "Valuer", "Forecaster", "Market, Funds & Sharia Checker"]],
    ["Clients & tokens", PINK, ["Client Interviewer", "Token Verifier", "Wrapper Analyst"]],
    ["Output", MUTED, ["Report Writer (not built)"]]];
  const pos = [[0.6, 1.55, 3.9, 1.75], [4.72, 1.55, 3.9, 1.75], [8.84, 1.55, 3.9, 1.75], [0.6, 3.55, 5.2, 2.9], [6.02, 3.55, 3.4, 2.9], [9.64, 3.55, 3.1, 2.9]];
  groups.forEach(([g, c, names], i) => {
    const [x, y, w, h] = pos[i];
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: PANEL }, line: { color: PANEL2 }, rectRadius: 0.12, objectName: g });
    T(s, g.toUpperCase(), { x: x + 0.25, y: y + 0.18, w: w - 0.4, h: 0.35, fontSize: 12, bold: true, color: c, charSpacing: 2 });
    T(s, names.map((n, k) => ({ text: n, options: { bullet: { code: "25CF" }, breakLine: k < names.length - 1 } })),
      { x: x + 0.25, y: y + 0.6, w: w - 0.4, h: h - 0.75, fontSize: 15, color: INK, paraSpaceAfter: 6 });
  }); }

// 5b ── Why an agent, and why it is hard to copy
{ const s = slide("Why it must be an agent, and why it is hard to copy", "The agent",
  "Rules software cannot read bilingual PDFs; a chatbot answers even without evidence. Moats: evidence that compounds, a verification method, UAE depth, a track record that cannot be backdated, built for the regulator, low cost to serve. See BUSINESS.md 7a–7b.");
  card(s, 0.6, 1.55, 4.6, 4.95, "Why an agent", "Reads unstructured filings, in Arabic and English\n\nPlans its own path: tries each analysis, plans the reading that closes a gap\n\nAsks before spending its reading budget\n\nRefuses instead of guessing: 14 of 14 trick questions", GOLD, "", 15);
  const moats = [["Evidence compounds", "Each page read once, reused for every client at $0"],
    ["A method, not a prompt", "Quote-to-page checks, publish gate, 677 tests"],
    ["UAE depth", "Arabic filings, Sharia screens, sukuk, tokenised property"],
    ["Track record", "4 real forecasts frozen 9 Dec 2026, scored on results"],
    ["Built for the regulator", "Client data never reaches the AI; every decision logged"]];
  moats.forEach(([h, b], i) => {
    const y = 1.55 + i * 1.0;
    dot(s, 5.6, y + 0.12, [GREEN, BLUE, GOLD, PINK, RED][i]);
    T(s, h, { x: 6.0, y, w: 2.9, h: 0.5, fontSize: 17, bold: true, color: INK });
    T(s, b, { x: 8.9, y: y + 0.02, w: 3.85, h: 0.85, fontSize: 14, color: MUTED });
  }); }

// 6 ── Demo video
{ const s = slide("Demo: three goals, run live", "Proof",
  "Insert the 2-minute screen recording with your webcam overlay here: Insert > Video > This Device, then resize it to fill the frame. Script: docs/SCRIPTS.md, part A.");
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 1.4, y: 1.5, w: 10.5, h: 4.9, fill: { color: PANEL }, line: { color: GOLD, width: 2, dashType: "dash" }, rectRadius: 0.12, objectName: "video frame" });
  T(s, "▶", { x: 1.4, y: 2.6, w: 10.5, h: 1.2, fontSize: 64, color: GOLD, align: "center" });
  T(s, "Insert the 2-minute demo video here", { x: 1.4, y: 3.9, w: 10.5, h: 0.5, fontSize: 22, bold: true, align: "center" });
  T(s, "Insert › Video › This Device · webcam overlay must be visible", { x: 1.4, y: 4.45, w: 10.5, h: 0.4, fontSize: 14, color: MUTED, align: "center" });
  T(s, "Try it yourself: the live demo link is in the README", { x: 1.4, y: 6.55, w: 10.5, h: 0.35, fontSize: 14, color: MUTED, align: "center" }); }

// 7 ── Results
{ const s = slide("What the agents returned on real filings and test cases", "Proof",
  "Aldar and DIB are real filings. FATIMA and TOK-PROP-001 are invented test cases, labelled as such everywhere.");
  const items = [["0.98x", "Aldar net debt to EBITDA, from 4 cited figures; matches the company's own 1.0x", GREEN, "REAL"],
    ["Refused", "Dubai Islamic Bank's room above its minimums: 3 missing figures named, 0 pages spent", GOLD, "REAL"],
    ["5 · 2 · 2 · 3", "FATIMA's 12 limits: kept · broken · to watch · unknown (never assumed kept)", BLUE, "TEST CASE"],
    ["4 breaches", "Tokenised tower: claims AED 130mn against 100mn audited; a '1-day' exit took 95 days", RED, "TEST CASE"]];
  items.forEach(([b, l, c, tag], i) => {
    const x = 0.6 + i * 3.08;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: 2.88, h: 4.7, fill: { color: PANEL }, line: { color: PANEL2 }, rectRadius: 0.12, objectName: "result " + i });
    T(s, tag, { x: x + 0.25, y: 1.85, w: 2.4, h: 0.3, fontSize: 11, bold: true, color: MUTED, charSpacing: 2 });
    T(s, b, { x: x + 0.25, y: 2.3, w: 2.5, h: 1.0, fontSize: 30, bold: true, color: c, fontFace: "Cambria" });
    T(s, l, { x: x + 0.25, y: 3.5, w: 2.4, h: 2.6, fontSize: 15 });
  }); }

// 8 ── Testing
{ const s = slide("Tested: right answers, and right refusals", "Trust",
  "A system that answered all 25 questions would score 11/25: it would be inventing 14 answers. Every failure in the table was found on real filings or in an audit, fixed, and locked in with a test.");
  stat(s, 0.6, 1.5, 2.9, "25/25", "graded questions: 11 answers + 14 refusals", GREEN);
  stat(s, 3.6, 1.5, 2.9, "677", "automated tests passing, 0 failing");
  stat(s, 6.6, 1.5, 2.9, "2,777", "cited facts, each with document, page and quote");
  stat(s, 9.6, 1.5, 3.1, "2", "genuine conflicts (Microsoft), both sent to a person", BLUE);
  const rows = [["Found on real filings", "Fix", "Retest"],
    ["The model converted AED '000 to millions itself", "AED_000 unit offered; no model arithmetic", "✓"],
    ["26 'conflicts' were two different banks", "Every fact carries its company", "✓ 0"],
    ["Press-release rounding flagged as contradiction", "Agreement = overlapping printed ranges", "✓ 16 pairs"],
    ["One company's dispute blocked every company", "Disputes scoped to the company", "✓"]];
  s.addTable(rows.map((r, i) => r.map(t => ({ text: t, options: { bold: i === 0, color: i === 0 ? GOLD : INK, fill: { color: i === 0 ? PANEL2 : PANEL } } }))),
    { x: 0.6, y: 3.75, w: 12.13, colW: [5.2, 5.0, 1.93], fontSize: 14, fontFace: "Calibri", border: { type: "solid", color: BG, pt: 2 }, rowH: 0.48, valign: "middle" }); }

// 9 ── Safety
{ const s = slide("Trust is enforced in code, not promised", "Trust",
  "Each line is backed by a named test. See SAFETY.md.");
  const rows = [["Cited or blocked", "A figure not in evidence, or not declared as derived from it, cannot be published. One altered digit is caught.", GREEN],
    ["Client data never reaches the model", "A test fails the build if any module that can call the model can open the client store.", BLUE],
    ["Refuses when the evidence is missing", "Names the exact missing figures; missing is never treated as zero.", GOLD],
    ["People approve spend and publishing", "AI pages are charged before the call, against a hard 100-page cap; 67 used.", PINK],
    ["Independent compliance", "Risk & Compliance does not report to the CIO; documents of equal standing that disagree go to a person.", RED]];
  rows.forEach(([h, b, c], i) => {
    const y = 1.55 + i * 1.03;
    dot(s, 0.75, y + 0.14, c);
    T(s, h, { x: 1.2, y, w: 4.3, h: 0.5, fontSize: 18, bold: true, color: c });
    T(s, b, { x: 5.5, y: y + 0.02, w: 7.2, h: 0.9, fontSize: 15 });
  }); }

// 10 ── Real / simulated / not built
{ const s = slide("What is real, what is simulated, what is not built", "Trust",
  "The guide asks us to identify any simulated integration clearly. This is that slide.");
  card(s, 0.6, 1.6, 3.9, 4.9, "Real", "Aldar, DIB, Emirates NBD, CBD, GFH, Air Arabia, plus Apple, Microsoft, NVIDIA, Amazon and Alphabet\n\n67 pages read by the AI model; 2,777 cited facts\n\n58 working skills", GREEN, "", 17);
  card(s, 4.72, 1.6, 3.9, 4.9, "Simulated (labelled)", "Client FATIMA and her signed policy\n\nTokenised tower TOK-PROP-001\n\nOn the public demo, AI reading is shown from its log; it runs on the operator's machine", PINK, "", 17);
  card(s, 8.84, 1.6, 3.9, 4.9, "Not built yet", "34 of 92 skills, each with its blocker shown\n\nArabic/English Report Writer\n\nReading token offering documents; licensed price data", MUTED, "", 17); }

// 11 ── Business canvas
{ const s = slide("Business model canvas", "Business",
  "Price is a hypothesis to test in customer conversations; no customer has agreed to it yet.");
  const cells = [["Customers", "DIFC/ADGM boutique managers; family offices; later, private-bank desks"],
    ["Value", "Cited answers, policy breaches and token checks in seconds; a trail from figure to page"],
    ["Channels", "Founder-led in DIFC/ADGM; compliance consultancies as partners; data platforms later"],
    ["Revenue", "Per-firm subscription: AED 2,500 / 6,500 a month; enterprise from 25,000 (hypothesis)"],
    ["Costs", "≈ AED 30k a month in year 1 (estimate); AI under 3% of the fee"],
    ["Key resources", "Evidence store; 58 tested skills; publish gate; graded test set"],
    ["Key activities", "Keep UAE issuers read and current; extend policy rules"],
    ["Partners", "Model provider; licensed price-data vendor (next)"],
    ["Metrics", "Reviews per client per month; refusal accuracy; hours saved"]];
  cells.forEach(([h, b], i) => {
    const x = 0.6 + (i % 3) * 4.12, y = 1.5 + Math.floor(i / 3) * 1.75;
    card(s, x, y, 3.95, 1.6, h, b, i < 3 ? GOLD : i < 6 ? BLUE : GREEN, "canvas " + h);
  }); }

// 12 ── Unit economics with chart
{ const s = slide("Each page is read once; every later answer is free", "Business",
  "Human time is an estimate: 5–10 minutes a page to find, transcribe and cross-check figures. SANAD's time is measured from the page ledger. Prices: Anthropic list, November 2026.");
  s.addChart(pres.charts.BAR, [{ name: "Hours", labels: ["A person (estimate)", "SANAD's AI reader (measured)"], values: [5.75, 0.48] }], {
    x: 0.6, y: 1.5, w: 6.6, h: 4.6, barDir: "bar", chartColors: [MUTED, GOLD], invertedColors: [MUTED, GOLD], varyColors: true,
    showTitle: true, title: "Hours to read and check 45 pages", titleColor: INK, titleFontSize: 14, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "outEnd", dataLabelColor: INK, dataLabelFontSize: 14, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.0\" h\"",
    catAxisLabelColor: INK, catAxisLabelFontSize: 13, catAxisLabelFontFace: "+mn-lt", valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, plotArea: { fill: { color: BG } } });
  T(s, "A person: 4–7½ hours (midpoint shown). SANAD: 38 s a page median.", { x: 0.6, y: 6.2, w: 6.6, h: 0.5, fontSize: 12, color: MUTED });
  stat(s, 7.7, 1.5, 5, "$0.07–0.11", "per page read (estimate from measured tokens)");
  stat(s, 7.7, 3.2, 5, "$1–2", "per company per reporting period");
  stat(s, 7.7, 4.9, 5, "$0", "per goal run: no AI calls after reading", GREEN); }

// 12b ── Margins and worst case
{ const s = slide("High margins, fast payback, and it survives a bad year", "Business",
  "All estimates, from BUSINESS.md 7c. Gross margin = price minus AI reading, hosting and support. Acquisition cost = year-1 sales budget AED 35,000 / 11 customers. Worst case: prices 40% lower and half the customers.");
  stat(s, 0.6, 1.5, 2.9, "93–95%", "gross margin on the Boutique plan (estimate)", GREEN);
  stat(s, 3.65, 1.5, 2.9, "1.4", "months to earn back the cost of winning a customer (estimate)");
  stat(s, 6.7, 1.5, 2.9, "12", "Boutique customers to break even (base case)", BLUE);
  stat(s, 9.75, 1.5, 3.0, "22", "to break even in the worst case: under 3% of ~790 firms", PINK);
  card(s, 0.6, 3.75, 3.95, 2.6, "1 · Direct", "Founder-led in DIFC and ADGM, opening with a free 60-day pilot on one anonymised client policy", GOLD, "", 15);
  card(s, 4.72, 3.75, 3.95, 2.6, "2 · Partners", "Compliance consultancies that help firms answer the DFSA suitability review reach exactly our buyers", BLUE, "", 15);
  card(s, 8.84, 3.75, 3.89, 2.6, "3 · Licence", "No advice given: start on a DIFC Innovation Licence (~USD 1,500 a year, reported); DFSA testing licence USD 5,000 if needed", GREEN, "", 15); }

// 13 ── Competitors
{ const s = slide("Where SANAD sits among the alternatives", "Business",
  "Clerent launched in DIFC around 7 Dec 2026 (Zawya, FF News). BridgeWise: Bloomberg Law, Finextra. Aveni: Dealroom. AlphaSense prices from Vendr and CostBench estimates.");
  const rows = [["Alternative", "What it does", "SANAD's difference"],
    ["AlphaSense, Hebbia, Rogo", "AI research over filings for analysts and bankers", "Adds the client's policy and suitability; refuses without evidence"],
    ["Clerent (DIFC, Dec 2026)", "Governed AI across the client lifecycle, incl. recommendations", "Checks the evidence behind holdings; refuses, never recommends"],
    ["BridgeWise (DIFC; $21m, Emirates NBD)", "AI stock ratings in many languages", "Checks a client's holdings against that client's policy"],
    ["Aveni (UK; £12m)", "Drafts suitability reports from conversations", "Checks the evidence in filings; UAE-first"],
    ["WealthAi (London)", "Compliance monitoring; suitability agent not yet live", "Built for UAE regulators; reads the filings"],
    ["CUSP Wealth", "UAE robo-adviser for retail investors", "Serves the adviser, not the end investor"],
    ["Excel + an analyst", "Today's real competitor", "Seconds instead of hours, with an audit trail"]];
  s.addTable(rows.map((r, i) => r.map((t, j) => ({ text: t, options: { bold: i === 0 || j === 0, color: i === 0 ? GOLD : j === 2 ? GREEN : INK, fill: { color: i === 0 ? PANEL2 : PANEL } } }))),
    { x: 0.6, y: 1.6, w: 12.13, colW: [3.3, 4.2, 4.63], fontSize: 14, fontFace: "Calibri", border: { type: "solid", color: BG, pt: 2 }, rowH: 0.62, valign: "middle" }); }

// 14 ── Close
{ const s = slide("Growth: UAE, then the GCC, then the world", "Close",
  "Close on the line: AI reads, code calculates, people decide. Ask the judges to try the live demo themselves.");
  const steps = [["2027 · UAE", "DIFC + ADGM: free 60-day pilots, then Boutique and Professional plans. Break-even at 12 Boutique customers"],
    ["2028 · GCC", "Saudi Arabia, Bahrain, Qatar: Arabic filings and Sharia screens are the edge"],
    ["2029+ · World", "Global filings and funds; 16,544 US registered advisers alone"]];
  steps.forEach(([h, b], i) => card(s, 0.6 + i * 4.12, 1.6, 3.95, 2.6, h, b, [GOLD, BLUE, GREEN][i]));
  T(s, "AI reads · code calculates · people decide", { x: 0.6, y: 4.7, w: 12.1, h: 0.8, fontSize: 32, bold: true, italic: true, color: GOLD, fontFace: "Cambria", align: "center" });
  T(s, "Try the live demo: the link is in the README · Not investment advice", { x: 0.6, y: 5.7, w: 12.1, h: 0.4, fontSize: 14, color: MUTED, align: "center" }); }

(async () => {
  const out = process.argv[2] || "SANAD-deck.pptx";
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("wrote", out);
})();
