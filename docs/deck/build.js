// SANAD pitch deck, premium style. Build: node build.js out.pptx, then python animate.py out.pptx
// Needs pptxgenjs, sharp, react, react-dom, react-icons. Every object is named "g<N>|...": animate.py
// fades group N up in order when the slide opens (title and eyebrow are group 0).
const pptxgen = require("pptxgenjs");
const sharp = require("sharp");
const React = require("react");
const RDS = require("react-dom/server");
const L = require("react-icons/lu");
const { applyTheme } = require("C:/Users/Kristhiha Pasupathi/.claude/skills/synced/99bcaec0-6d8c-45ef-bff1-6d8a808cf589_8c7b3461-d8d8-45a6-91ce-d499f0635469/pptx/scripts/apply_theme.js");

const NAVY = "070B1A", NAVY2 = "0E1A3A", INK = "F4F1EA", MUTED = "A3ACC2", GOLD = "F5B942",
  TEAL = "2DD4BF", CORAL = "FF7A6B", SKY = "60A5FA", VIOLET = "A78BFA", GREY = "5B6478",
  TBL_H = "1B2850", TBL_R = "111A33";
const HEAD = "Century Gothic", BODY = "Calibri";
const THEME = { name: "SANAD Premium", headFontFace: HEAD, bodyFontFace: BODY,
  colors: { dk1: NAVY, lt1: INK, dk2: NAVY2, lt2: MUTED, accent1: GOLD, accent2: TEAL, accent3: CORAL,
    accent4: SKY, accent5: VIOLET, accent6: GREY, hlink: SKY, folHlink: MUTED } };

// ── artwork, drawn as SVG and rasterised ───────────────────────────────────────────────
const PW = 2400, PH = 1350;
const orb = (id, cx, cy, r, c, op) =>
  `<radialGradient id="${id}" cx="${cx}" cy="${cy}" r="${r}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#${c}" stop-opacity="${op}"/><stop offset="0.55" stop-color="#${c}" stop-opacity="${op * 0.35}"/><stop offset="1" stop-color="#${c}" stop-opacity="0"/></radialGradient>`;
function star(cx, cy, R, op, wdt = 2) { // two overlapping squares: an eight-point star
  const sq = (a0) => [0, 1, 2, 3].map(k => { const a = a0 + k * Math.PI / 2; return `${cx + R * Math.cos(a)},${cy + R * Math.sin(a)}`; }).join(" ");
  return `<polygon points="${sq(Math.PI / 4)}" fill="none" stroke="#${GOLD}" stroke-opacity="${op}" stroke-width="${wdt}"/>` +
         `<polygon points="${sq(0)}" fill="none" stroke="#${GOLD}" stroke-opacity="${op}" stroke-width="${wdt}"/>`;
}
function bg(orbs, extra = "") {
  const defs = orbs.map((o, i) => orb("o" + i, ...o)).join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${PW}" height="${PH}"><defs>
    <linearGradient id="base" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#${NAVY}"/><stop offset="1" stop-color="#${NAVY2}"/></linearGradient>${defs}</defs>
    <rect width="${PW}" height="${PH}" fill="url(#base)"/>${orbs.map((_, i) => `<rect width="${PW}" height="${PH}" fill="url(#o${i})"/>`).join("")}${extra}</svg>`;
}
const dots = (x0, y0, cols, rows, gap, op) => { let s = ""; for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) s += `<circle cx="${x0 + i * gap}" cy="${y0 + j * gap}" r="3" fill="#${INK}" fill-opacity="${op}"/>`; return s; };
const ART = {
  hero: bg([[1900, 420, 1000, GOLD, 0.34], [150, 1350, 900, TEAL, 0.22], [1200, 700, 700, VIOLET, 0.08]],
    [560, 450, 340, 230, 120].map((R, i) => star(1830, 640, R, [0.30, 0.22, 0.16, 0.11, 0.08][i], 3)).join("") + dots(90, 90, 6, 4, 40, 0.18)),
  a: bg([[2350, -50, 1000, GOLD, 0.17], [0, 1400, 900, TEAL, 0.12]], star(2230, 1180, 300, 0.06) + star(2230, 1180, 190, 0.05)),
  b: bg([[0, 1400, 1000, GOLD, 0.14], [2400, 0, 900, SKY, 0.12]], star(2240, 1200, 260, 0.05) + dots(2180, 70, 5, 3, 36, 0.12)),
};
async function png(svg, w, h) { return "image/png;base64," + (await sharp(Buffer.from(svg)).resize(w, h).png().toBuffer()).toString("base64"); }
const iconCache = {};
async function iconData(name, color) {
  const k = name + color; if (iconCache[k]) return iconCache[k];
  const C = L[name]; if (!C) throw new Error("no icon " + name);
  const svg = RDS.renderToStaticMarkup(React.createElement(C, { size: 256, color: "#" + color, strokeWidth: 1.75 }));
  return (iconCache[k] = await png(svg.includes("xmlns=") ? svg : svg.replace("<svg", "<svg xmlns=\"http://www.w3.org/2000/svg\""), 256, 256));
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
  pres.title = "SANAD - AI agents for UAE wealth managers";
  const bgHero = await png(ART.hero, PW, PH), bgA = await png(ART.a, PW, PH), bgB = await png(ART.b, PW, PH);

  const footer = [{ text: { text: "SANAD · سند", options: { x: 0.6, y: 7.0, w: 3, h: 0.3, fontSize: 10, bold: true, color: GOLD, fontFace: HEAD, isTextBox: true, margin: 0 } } },
    { text: { text: "AI reads · code calculates · people decide", options: { x: 3.0, y: 7.0, w: 7.33, h: 0.3, fontSize: 10, color: MUTED, fontFace: BODY, isTextBox: true, margin: 0, align: "center" } } }];
  pres.defineSlideMaster({ title: "SANAD Hero", background: { data: bgHero },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.95, w: 6.0, h: 1.45,
      fontSize: 88, bold: true, color: INK, fontFace: HEAD, align: "left", valign: "middle", margin: 0 }, text: "" } }] });
  for (const [name, data] of [["SANAD Content A", bgA], ["SANAD Content B", bgB]])
    pres.defineSlideMaster({ title: name, background: { data }, margin: [0.5, 0.6, 0.6, 0.6],
      objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.78, w: 12.1, h: 0.85,
        fontSize: 30, bold: true, color: INK, fontFace: HEAD, valign: "middle", align: "left", margin: 0 }, text: "" } }, ...footer],
      slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: MUTED, align: "right" } });

  // ── helpers ─────────────────────────────────────────────────────────────────────────
  let sec = "", flip = false;
  function slide(eyebrow, title, section, notes, master) {
    if (section !== sec) { pres.addSection({ title: section }); sec = section; }
    if (!master) { master = flip ? "SANAD Content B" : "SANAD Content A"; flip = !flip; }
    const s = pres.addSlide({ masterName: master, sectionTitle: section });
    s.addText(title, { placeholder: "title" });
    if (eyebrow) T(s, 0, eyebrow, { x: 0.6, y: 0.42, w: 9, h: 0.32, fontSize: 12, bold: true, color: GOLD, charSpacing: 4, fontFace: HEAD });
    if (notes) s.addNotes(notes);
    return s;
  }
  const T = (s, g, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontFace: BODY, color: INK, margin: 0, valign: "top", objectName: `g${g}|text` }, o));
  const glass = (s, g, x, y, w, h, o = {}) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, Object.assign({ x, y, w, h, rectRadius: 0.16,
    fill: { color: "FFFFFF", transparency: 93 }, line: { color: "FFFFFF", transparency: 84, width: 0.75 }, objectName: `g${g}|glass` }, o));
  const solid = (s, g, x, y, w, h, color, o = {}) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, Object.assign({ x, y, w, h, rectRadius: 0.16,
    fill: { color }, line: { color, width: 0 }, objectName: `g${g}|solid` }, o));
  async function icon(s, g, name, x, y, d, color, ring = true) {
    if (ring) s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color, transparency: 82 }, line: { color, transparency: 55, width: 0.75 }, objectName: `g${g}|icon ring` });
    const p = ring ? d * 0.26 : 0, iw = d - 2 * p;
    s.addImage({ data: await iconData(name, color), x: x + p, y: y + p, w: iw, h: iw, objectName: `g${g}|icon`, altText: name.replace(/^Lu/, "") + " icon" });
  }
  const pill = (s, g, x, y, w, text, color, o = {}) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.34, rectRadius: 0.17, fill: { color, transparency: 80 }, line: { color, transparency: 40, width: 0.75 }, objectName: `g${g}|pill` });
    T(s, g, text, Object.assign({ x, y, w, h: 0.34, fontSize: 10, bold: true, color, align: "center", valign: "middle", charSpacing: 2 }, o));
  };
  async function card(s, g, x, y, w, h, ic, head, body, col = GOLD, size = 14) {
    glass(s, g, x, y, w, h);
    await icon(s, g, ic, x + 0.28, y + 0.28, 0.7, col);
    T(s, g, head, { x: x + 0.28, y: y + 1.12, w: w - 0.56, h: 0.45, fontSize: 18, bold: true, color: col, fontFace: HEAD });
    if (body) T(s, g, body, { x: x + 0.28, y: y + 1.6, w: w - 0.56, h: h - 1.75, fontSize: size, color: INK });
  }
  function stat(s, g, x, y, w, h, big, label, col = GOLD, bigSize = 40) {
    glass(s, g, x, y, w, h);
    T(s, g, big, { x: x + 0.25, y: y + 0.22, w: w - 0.5, h: 0.8, fontSize: bigSize, bold: true, color: col, fontFace: HEAD, valign: "middle", fit: "none" });
    T(s, g, label, { x: x + 0.25, y: y + 1.07, w: w - 0.5, h: h - 1.2, fontSize: 13, color: MUTED });
  }
  const tableOpts = (o) => Object.assign({ fontFace: BODY, border: { type: "solid", color: NAVY, pt: 2 }, valign: "middle", margin: [0, 0.12, 0, 0.12] }, o);

  // 1 ── Title
  { const s = slide(null, "SANAD", "Opening",
    "SANAD means 'support' and 'chain of evidence'. One line: a team of AI agents that does the evidence work behind every holding a UAE wealth manager puts in front of a client.", "SANAD Hero");
    pill(s, 0, 0.8, 1.35, 4.7, "CREATE AI AGENTS CHAMPIONSHIP · DUBAI", GOLD);
    T(s, 0, "سند", { x: 5.05, y: 1.95, w: 2.3, h: 1.45, fontSize: 64, bold: true, color: GOLD, valign: "middle", rtlMode: true });
    T(s, 1, "A team of AI agents for UAE wealth managers", { x: 0.8, y: 3.5, w: 6.6, h: 1.0, fontSize: 26, color: INK, fontFace: HEAD });
    T(s, 2, "AI reads · code calculates · people decide", { x: 0.8, y: 4.6, w: 7.6, h: 0.45, fontSize: 20, italic: true, color: GOLD });
    [["14", "AI agents"], ["2,777", "cited facts"], ["751", "tests passing"]].forEach(([n, l], i) => {
      const x = 0.8 + i * 2.35;
      glass(s, 3 + i, x, 5.35, 2.15, 1.05);
      T(s, 3 + i, n, { x: x + 0.22, y: 5.45, w: 1.8, h: 0.5, fontSize: 24, bold: true, color: [GOLD, TEAL, SKY][i], fontFace: HEAD });
      T(s, 3 + i, l, { x: x + 0.22, y: 5.94, w: 1.8, h: 0.35, fontSize: 12, color: MUTED });
    });
    T(s, 6, "Submission · January 2027", { x: 0.8, y: 6.75, w: 6, h: 0.35, fontSize: 13, color: MUTED }); }

  // 2 ── Problem
  { const s = slide("01 · THE PROBLEM", "Every holding a client sees must be proven", "The problem",
    "The duty is the same for a 5-person DIFC boutique as for a private bank. The boutique has no research team.");
    const items = [["LuFileText", "200-page reports", "An analyst reads annual reports by hand to find a handful of figures, for every company a client holds."],
      ["LuSearchCheck", "Numbers re-checked", "Compliance re-checks each figure before it reaches a client. There is no trail from figure to page."],
      ["LuSlidersHorizontal", "Policy vs spreadsheet", "Each review compares holdings with the limits the client signed, one spreadsheet at a time."]];
    for (const [i, [ic, h, b]] of items.entries()) await card(s, i + 1, 0.6 + i * 4.14, 1.95, 3.85, 3.15, ic, h, b, GOLD, 15);
    solid(s, 4, 0.6, 5.4, 12.13, 1.2, GOLD);
    await icon(s, 4, "LuHouse", 0.9, 5.62, 0.76, NAVY, false);
    T(s, 4, [{ text: "Now tokenised property is arriving.  ", options: { bold: true } },
      { text: "Its brochures are claims, not evidence. Someone has to check them against the developer's audited accounts before a client buys." }],
      { x: 1.9, y: 5.5, w: 10.6, h: 1.0, fontSize: 16, color: NAVY, valign: "middle" }); }

  // 3 ── Evidence of demand
  { const s = slide("02 · PROOF OF PAIN", "The pain is real, and buyers already pay", "The problem",
    "Sources: Waystone on the DFSA suitability review (Dear SEO letter 28 Nov 2025); AdvisoryAI survey of 150+ UK advisers, Oct 2025 (Professional Adviser); Dealroom (Aveni £12m, June 2026); Bloomberg Law (BridgeWise $21m, Emirates NBD participating); DFSA AI survey as reported (71%); ACA Group 2026 via Neurons Lab (<20%). UK figures are used where no UAE survey exists. Full list: VALIDATION.md. UPDATE the bottom line with your real conversation count and one quote once you have them.");
    [["2026", "the DFSA is reviewing suitability at UAE firms right now", GOLD],
     ["72%", "of advisers spend 1–7 hours on one suitability report (UK survey)", CORAL],
     ["£12m", "raised by Aveni for AI suitability; BridgeWise raised $21m with Emirates NBD", TEAL],
     ["<20%", "of firms use AI inside compliance, while 71% of DIFC firms use AI", SKY]]
      .forEach(([b, l, c], i) => stat(s, i + 1, 0.6 + i * 3.08, 1.95, 2.88, 2.1, b, l, c));
    for (const [i, [ic, h, b, c]] of [["LuUsers", "Who is affected", "Advisers and compliance officers who must prove each holding suits the client, and clients when an unsuitable product slips through.", GOLD],
      ["LuGauge", "Measured in SANAD", "2,777 cited facts from 67 AI-read pages · every agent run under 1 second · 4 errors stopped before reaching a person · 25/25 graded questions", TEAL]].entries()) {
      const x = 0.6 + i * 6.13, g = 5 + i;
      glass(s, g, x, 4.3, 6.0, 2.05);
      await icon(s, g, ic, x + 0.28, 4.48, 0.62, c);
      T(s, g, h, { x: x + 1.08, y: 4.48, w: 4.6, h: 0.62, fontSize: 18, bold: true, color: c, fontFace: HEAD, valign: "middle" });
      T(s, g, b, { x: x + 0.28, y: 5.25, w: 5.45, h: 1.0, fontSize: 14 });
    }
    T(s, 7, "Customer conversations are logged in the app's Impact page: role and firm only, never names. Target: 10 before the semi-final.", { x: 0.6, y: 6.5, w: 12.1, h: 0.35, fontSize: 12, color: MUTED }); }

  // 4 ── Customers
  { const s = slide("03 · WHO IT IS FOR", "The duty, without the research team", "The problem",
    "Sources: DIFC H1 2026 results as reported (592); ADGM Q3 2026 (199); DLD tokenisation forecast. Also: the DFSA is running a suitability thematic review in 2026. Full sources in BUSINESS.md.");
    glass(s, 1, 0.6, 1.95, 4.2, 4.65);
    T(s, 1, "~790", { x: 0.9, y: 2.15, w: 3.7, h: 1.1, fontSize: 66, bold: true, color: GOLD, fontFace: HEAD });
    T(s, 1, "wealth and asset managers in DIFC (592) and ADGM (199), 2026", { x: 0.9, y: 3.3, w: 3.6, h: 0.8, fontSize: 14, color: MUTED });
    s.addShape(pres.shapes.LINE, { x: 0.9, y: 4.3, w: 3.6, h: 0, line: { color: "FFFFFF", transparency: 80, width: 0.75 }, objectName: "g2|rule" });
    T(s, 2, "AED 60bn", { x: 0.9, y: 4.5, w: 3.7, h: 0.75, fontSize: 38, bold: true, color: TEAL, fontFace: HEAD });
    T(s, 2, "tokenised Dubai property by 2033 (Dubai Land Department forecast)", { x: 0.9, y: 5.3, w: 3.6, h: 0.8, fontSize: 14, color: MUTED });
    const tiers = [["Boutique managers in DIFC and ADGM", "First target. Full suitability duty, no in-house research. Buyer: managing partner or CIO.", "FIRST TARGET"],
      ["Single- and multi-family offices", "Concentrated local holdings, and real-estate tokens now on offer. Buyer: head of the family office.", "NEXT"],
      ["Private banks' advisory desks", "Volume of client reviews, and an audit trail a regulator can follow. Buyer: head of advisory.", "LATER"]];
    tiers.forEach(([h, b, tag], i) => {
      const y = 1.95 + i * 1.6, g = 3 + i;
      glass(s, g, 5.1, y, 7.63, 1.45);
      s.addShape(pres.shapes.OVAL, { x: 5.35, y: y + 0.36, w: 0.72, h: 0.72, fill: { color: i ? "FFFFFF" : GOLD, transparency: i ? 88 : 0 }, line: { color: GOLD, width: 1 }, objectName: `g${g}|num` });
      T(s, g, String(i + 1), { x: 5.35, y: y + 0.36, w: 0.72, h: 0.72, fontSize: 22, bold: true, color: i ? GOLD : NAVY, align: "center", valign: "middle", fontFace: HEAD });
      T(s, g, h, { x: 6.35, y: y + 0.2, w: 4.6, h: 0.45, fontSize: 17, bold: true, fontFace: HEAD });
      pill(s, g, 11.05, y + 0.22, 1.45, tag, i ? MUTED : GOLD, { fontSize: 9 });
      T(s, g, b, { x: 6.35, y: y + 0.7, w: 6.2, h: 0.65, fontSize: 14, color: MUTED });
    }); }

  // 5 ── How it works
  { const s = slide("04 · THE AGENT", "One goal in. A cited answer out.", "The agent",
    "This is the guide's definition of an agent: receive a goal, determine steps, use tools and data, take action, return a result.");
    const steps = [["LuTarget", "Goal", "Company question, client review or token check", INK],
      ["LuRoute", "Plan", "Coordinator Saqr finds what the evidence can answer; the CIO weighs the cost", GOLD],
      ["LuBookOpen", "Read", "Filings Reader: the only AI step. Every fact quotes its page", SKY],
      ["LuCalculator", "Calculate", "Analysts are code: ratios, limits, fee stacks. They cannot invent", TEAL],
      ["LuShieldCheck", "Gate", "Risk & Compliance blocks any figure not in evidence", CORAL],
      ["LuUserCheck", "You decide", "Approve, send back, or approve a reading", GOLD]];
    s.addShape(pres.shapes.LINE, { x: 1.2, y: 2.55, w: 10.95, h: 0, line: { color: GOLD, transparency: 55, width: 1.5, dashType: "dash" }, objectName: "g1|flow line" });
    for (const [i, [ic, h, b, c]] of steps.entries()) {
      const x = 0.6 + i * 2.05, g = 2 + i;
      s.addShape(pres.shapes.OVAL, { x: x + 0.22, y: 1.95, w: 1.2, h: 1.2, fill: { color: NAVY }, line: { color: c, width: 1.5 }, objectName: `g${g}|node` });
      await icon(s, g, ic, x + 0.22, 1.95, 1.2, c);
      T(s, g, "0" + (i + 1), { x: x + 0.22, y: 3.35, w: 1.7, h: 0.3, fontSize: 11, bold: true, color: MUTED, charSpacing: 3 });
      T(s, g, h, { x: x + 0.22, y: 3.65, w: 1.8, h: 0.45, fontSize: 18, bold: true, color: c, fontFace: HEAD });
      T(s, g, b, { x: x + 0.22, y: 4.15, w: 1.78, h: 1.7, fontSize: 13, color: INK });
    }
    glass(s, 8, 0.6, 6.0, 12.13, 0.62, { rectRadius: 0.31 });
    T(s, 8, "Every step is logged with its agent, reason, tool, result and timing. Refusing is a valid result.", { x: 0.9, y: 6.0, w: 11.6, h: 0.62, fontSize: 15, italic: true, color: INK, valign: "middle", align: "center" }); }

  // 6 ── Agent team
  { const s = slide("05 · THE TEAM", "Fourteen agents, organised like a real firm", "The agent",
    "Risk & Compliance holds publish authority and does not report to the CIO, so the side whose work is blocked cannot overrule the block. The Report Writer is not built yet.");
    const groups = [["Leadership", GOLD, "LuLandmark", ["Chief Investment Officer", "Chief Risk & Compliance Officer"], [0.6, 1.95, 3.9, 1.8], 1],
      ["Coordination", SKY, "LuNetwork", ["Coordinator · Saqr"], [4.72, 1.95, 3.9, 1.8], 1],
      ["Evidence", SKY, "LuBookOpen", ["Filings Reader (AI)", "Fact Checker"], [8.84, 1.95, 3.9, 1.8], 1],
      ["Analysts", TEAL, "LuCalculator", ["Business Health Checker", "Debt & Sukuk Detective", "Valuer", "Forecaster", "Market, Funds & Sharia"], [0.6, 3.95, 5.2, 2.75], 2],
      ["Clients & tokens", VIOLET, "LuUsers", ["Client Profile Specialist", "Token Verifier", "Wrapper Analyst"], [6.02, 3.95, 3.4, 2.75], 1],
      ["Output", MUTED, "LuFileText", ["Report Writer (not built)"], [9.64, 3.95, 3.09, 2.75], 1]];
    for (const [i, [name, c, ic, people, [x, y, w, h], cols]] of groups.entries()) {
      const g = i + 1;
      glass(s, g, x, y, w, h);
      await icon(s, g, ic, x + 0.25, y + 0.2, 0.46, c);
      T(s, g, name.toUpperCase(), { x: x + 0.85, y: y + 0.25, w: w - 1.1, h: 0.36, fontSize: 12, bold: true, color: c, charSpacing: 3, valign: "middle" });
      const cw = (w - 0.5 - (cols - 1) * 0.15) / cols;
      people.forEach((p, k) => {
        const col = cols === 2 ? (k < 3 ? 0 : 1) : 0, row = cols === 2 ? (k < 3 ? k : k - 3) : k;
        const px = x + 0.25 + col * (cw + 0.15), py = y + 0.82 + row * 0.5;
        s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: px, y: py, w: cw, h: 0.4, rectRadius: 0.2, fill: { color: c, transparency: 85 }, line: { color: c, transparency: 60, width: 0.75 }, objectName: `g${g}|chip` });
        T(s, g, p, { x: px + 0.15, y: py, w: cw - 0.3, h: 0.4, fontSize: 13, valign: "middle" });
      });
    } }

  // 7 ── Why an agent / moat
  { const s = slide("06 · WHY AN AGENT", "An agent by necessity. Hard to copy by design.", "The agent",
    "Rules software cannot read bilingual PDFs; a chatbot answers even without evidence. Moats: evidence that compounds, a verification method, UAE depth, a track record that cannot be backdated, built for the regulator, low cost to serve. See BUSINESS.md 7a–7b.");
    solid(s, 1, 0.6, 1.95, 4.6, 4.75, GOLD);
    await icon(s, 1, "LuBot", 0.9, 2.2, 0.75, NAVY, false);
    T(s, 1, "Why an agent", { x: 0.9, y: 3.05, w: 4.0, h: 0.5, fontSize: 22, bold: true, color: NAVY, fontFace: HEAD });
    T(s, 1, ["Reads unstructured filings, in Arabic and English", "Plans its own path, and plans the reading that closes a gap", "Asks before spending its reading budget", "Refuses instead of guessing: 14 of 14 trick questions"]
      .map((t, k, a) => ({ text: t, options: { bullet: { code: "25C6" }, breakLine: k < a.length - 1 } })),
      { x: 0.9, y: 3.65, w: 4.05, h: 2.9, fontSize: 15, color: NAVY, paraSpaceAfter: 8 });
    const moats = [["LuDatabase", "Evidence compounds", "Each page read once, reused for every client at $0", TEAL],
      ["LuFlaskConical", "A method, not a prompt", "Quote-to-page checks, publish gate, 751 tests", SKY],
      ["LuLanguages", "UAE depth", "Arabic filings, Sharia screens, sukuk, tokenised property", GOLD],
      ["LuTrendingUp", "Track record", "4 live forecasts frozen 9 Dec 2026; hold-out test misses 6.2% vs 17.5%", VIOLET],
      ["LuLock", "Built for the regulator", "Client data never reaches the AI; every decision logged", CORAL]];
    for (const [i, [ic, h, b, c]] of moats.entries()) {
      const y = 1.95 + i * 0.96, g = 2 + i;
      glass(s, g, 5.5, y, 7.23, 0.84);
      await icon(s, g, ic, 5.68, y + 0.15, 0.54, c);
      T(s, g, h, { x: 6.42, y, w: 2.75, h: 0.84, fontSize: 15, bold: true, fontFace: HEAD, valign: "middle" });
      T(s, g, b, { x: 9.2, y, w: 3.35, h: 0.84, fontSize: 13, color: MUTED, valign: "middle" });
    } }

  // 8 ── Demo video
  { const s = slide("07 · LIVE DEMO", "Demo: three goals, run live", "Proof",
    "Insert the 2-minute screen recording with your webcam overlay here: Insert > Video > This Device, then resize it to fill the frame. Script: docs/SCRIPTS.md, part A.");
    glass(s, 1, 1.4, 1.9, 10.53, 4.55, { line: { color: GOLD, transparency: 30, width: 1.5, dashType: "dash" } });
    s.addShape(pres.shapes.OVAL, { x: 6.0, y: 2.6, w: 1.33, h: 1.33, fill: { color: GOLD }, line: { color: GOLD, width: 0 }, objectName: "g2|play" });
    await icon(s, 2, "LuPlay", 6.36, 2.96, 0.62, NAVY, false);
    T(s, 3, "Insert the 2-minute demo video here", { x: 1.4, y: 4.2, w: 10.53, h: 0.5, fontSize: 22, bold: true, align: "center", fontFace: HEAD });
    T(s, 3, "Insert › Video › This Device · webcam overlay must be visible", { x: 1.4, y: 4.75, w: 10.53, h: 0.4, fontSize: 14, color: MUTED, align: "center" });
    T(s, 4, "Try it yourself: the live demo link is in the README", { x: 1.4, y: 6.55, w: 10.53, h: 0.35, fontSize: 14, color: GOLD, align: "center" }); }

  // 9 ── Results
  { const s = slide("08 · RESULTS", "What the agents returned on real filings", "Proof",
    "Aldar and DIB are real filings. FATIMA and TOK-PROP-001 are invented test cases, labelled as such everywhere.");
    const items = [["LuScale", "0.98x", "Aldar net debt to EBITDA, from 4 cited figures; matches the company's own 1.0x", TEAL, "REAL"],
      ["LuBan", "Refused", "Dubai Islamic Bank's room above its minimums: 3 missing figures named, 0 pages spent", GOLD, "REAL"],
      ["LuSlidersHorizontal", "12 limits", "FATIMA's policy: 5 kept · 2 broken · 2 to watch · 3 unknown (never assumed kept)", SKY, "TEST CASE"],
      ["LuTriangleAlert", "4 breaches", "Tokenised tower: claims AED 130mn against 100mn audited; a '1-day' exit took 95 days", CORAL, "TEST CASE"]];
    for (const [i, [ic, b, l, c, tag]] of items.entries()) {
      const x = 0.6 + i * 3.08, g = i + 1;
      glass(s, g, x, 1.95, 2.88, 4.7);
      await icon(s, g, ic, x + 0.28, 2.25, 0.72, c);
      pill(s, g, x + 1.3, 2.44, 1.32, tag, tag === "REAL" ? TEAL : VIOLET, { fontSize: 9 });
      T(s, g, b, { x: x + 0.28, y: 3.25, w: 2.4, h: 0.8, fontSize: 30, bold: true, color: c, fontFace: HEAD, valign: "middle" });
      s.addShape(pres.shapes.LINE, { x: x + 0.28, y: 4.2, w: 2.32, h: 0, line: { color: c, transparency: 50, width: 1 }, objectName: `g${g}|rule` });
      T(s, g, l, { x: x + 0.28, y: 4.4, w: 2.35, h: 2.1, fontSize: 14 });
    } }

  // 10 ── Hold-out test
  { const s = slide("09 · TRACK RECORD", "Checked against what the companies filed", "Proof",
    "Hold-out test: for 70 money figures with three cited years, the latest year was hidden, predicted from the two before with the unchanged trend forecaster, and checked against the filing. Median miss 6.2% against 17.5% for 'same as last year'. NVIDIA is shown because it fails: its growth slowed. This is a test on figures as later reported, not a record of past predictions; the four live forecasts are scored when results arrive. Ratio sheet: Aldar's net and EBITDA margins, calculated by code from cited figures, match the margins Aldar prints itself. Run it: python -m sanad backtest.");
    glass(s, 1, 0.6, 1.95, 7.3, 4.75);
    T(s, 1, "Hide the latest year, predict it, check it", { x: 0.88, y: 2.12, w: 6.8, h: 0.42, fontSize: 18, bold: true, color: GOLD, fontFace: HEAD });
    T(s, 1, "Median miss, % of the filed figure (lower is better) · 70 figures", { x: 0.88, y: 2.55, w: 6.8, h: 0.32, fontSize: 12, color: MUTED });
    s.addChart(pres.charts.BAR, [
      { name: "SANAD trend", labels: ["Apple", "Microsoft", "NVIDIA", "All 70"], values: [4.9, 5.0, 47.6, 6.2] },
      { name: "Same as last year", labels: ["Apple", "Microsoft", "NVIDIA", "All 70"], values: [7.4, 13.4, 36.2, 17.5] }],
      { x: 0.8, y: 2.9, w: 6.9, h: 3.65, barDir: "col", barGrouping: "clustered", barGapWidthPct: 55, barOverlapPct: -8,
        chartColors: [GOLD, GREY], showValue: true, dataLabelPosition: "outEnd", dataLabelColor: INK,
        dataLabelFontSize: 12, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.0",
        showLegend: true, legendPos: "t", legendColor: INK, legendFontSize: 12, legendFontFace: "+mn-lt",
        catAxisLabelColor: INK, catAxisLabelFontSize: 13, catAxisLabelFontFace: "+mn-lt",
        valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
        catAxisLineShow: false, objectName: "g2|hold-out chart" });
    glass(s, 3, 8.2, 1.95, 4.53, 1.75);
    T(s, 3, "6.2% vs 17.5%", { x: 8.45, y: 2.08, w: 4.1, h: 0.75, fontSize: 32, bold: true, color: TEAL, fontFace: HEAD, valign: "middle" });
    T(s, 3, "typical miss: SANAD's trend vs 'same as last year'; 38 of 70 within 10%", { x: 8.45, y: 2.88, w: 4.05, h: 0.7, fontSize: 13, color: MUTED });
    glass(s, 4, 8.2, 3.85, 4.53, 1.3);
    await icon(s, 4, "LuBadgeCheck", 8.45, 3.98, 0.55, GOLD);
    T(s, 4, "Microsoft revenue, FY2025", { x: 9.2, y: 3.98, w: 3.4, h: 0.4, fontSize: 15, bold: true, fontFace: HEAD });
    T(s, 4, "Predicted USD 283.5bn · filed 281.7bn (10-K p49)", { x: 9.2, y: 4.4, w: 3.4, h: 0.65, fontSize: 13, color: MUTED });
    glass(s, 5, 8.2, 5.3, 4.53, 1.4);
    await icon(s, 5, "LuCalculator", 8.45, 5.43, 0.55, TEAL);
    T(s, 5, "Ratio sheet, Aldar FY2025", { x: 9.2, y: 5.43, w: 3.4, h: 0.4, fontSize: 15, bold: true, fontFace: HEAD });
    T(s, 5, "Net margin 26.1% · Aldar prints 26%\nEBITDA margin 33.2% · Aldar prints 33%", { x: 9.2, y: 5.85, w: 3.4, h: 0.75, fontSize: 13, color: MUTED }); }

  // 11 ── Testing
  { const s = slide("10 · TESTING", "Right answers, and right refusals", "Trust",
    "A system that answered all 25 questions would score 11/25: it would be inventing 14 answers. Every failure in the table was found on real filings or in an audit, fixed, and locked in with a test.");
    [["25/25", "graded questions: 11 answers + 14 refusals", TEAL], ["751", "automated tests passing, 0 failing", GOLD],
     ["2,777", "cited facts, each with document, page and quote", SKY], ["2", "genuine conflicts (Microsoft), both sent to a person", VIOLET]]
      .forEach(([b, l, c], i) => stat(s, i + 1, 0.6 + i * 3.08, 1.95, 2.88, 1.8, b, l, c));
    const rows = [["Found on real filings", "Fix", "Retest"],
      ["The model converted AED '000 to millions itself", "AED_000 unit offered; no model arithmetic", "✓"],
      ["26 'conflicts' were two different banks", "Every fact carries its company", "✓ 0"],
      ["Press-release rounding flagged as contradiction", "Agreement = overlapping printed ranges", "✓ 16 pairs"],
      ["One company's dispute blocked every company", "Disputes scoped to the company", "✓"]];
    s.addTable(rows.map((r, i) => r.map((t, j) => ({ text: t, options: { bold: i === 0, color: i === 0 ? GOLD : j === 2 ? TEAL : INK, fill: { color: i === 0 ? TBL_H : TBL_R } } }))),
      tableOpts({ x: 0.6, y: 4.05, w: 12.13, colW: [5.2, 5.0, 1.93], fontSize: 14, rowH: 0.5, objectName: "g5|table" })); }

  // 12 ── Safety
  { const s = slide("11 · TRUST & SAFETY", "Trust is enforced in code, not promised", "Trust",
    "Each line is backed by a named test. See SAFETY.md.");
    glass(s, 1, 0.6, 1.95, 3.4, 4.75);
    await icon(s, 1, "LuShieldCheck", 1.15, 2.35, 2.3, GOLD);
    T(s, 1, "5 rules", { x: 0.85, y: 4.85, w: 2.9, h: 0.6, fontSize: 30, bold: true, color: GOLD, fontFace: HEAD, align: "center" });
    T(s, 1, "each one backed by a named automated test", { x: 0.85, y: 5.45, w: 2.9, h: 0.9, fontSize: 13, color: MUTED, align: "center" });
    const rows = [["LuFingerprint", "Cited or blocked", "A figure not in evidence, or not declared as derived from it, cannot be published. One altered digit is caught.", TEAL],
      ["LuLock", "Client data stays out", "A test fails the build if any module that can call the model can open the client store.", SKY],
      ["LuBan", "Refuses without evidence", "Names the exact missing figures; missing is never treated as zero.", GOLD],
      ["LuUserCheck", "People approve spend", "AI pages are charged before the call, against a hard 100-page cap; 67 used. People approve publishing.", VIOLET],
      ["LuScale", "Independent compliance", "Risk & Compliance does not report to the CIO; equal documents that disagree go to a person.", CORAL]];
    for (const [i, [ic, h, b, c]] of rows.entries()) {
      const y = 1.95 + i * 0.96, g = 2 + i;
      glass(s, g, 4.25, y, 8.48, 0.84);
      await icon(s, g, ic, 4.42, y + 0.15, 0.54, c);
      T(s, g, h, { x: 5.15, y, w: 2.9, h: 0.84, fontSize: 15, bold: true, color: c, fontFace: HEAD, valign: "middle" });
      T(s, g, b, { x: 8.1, y, w: 4.5, h: 0.84, fontSize: 12.5, valign: "middle" });
    } }

  // 13 ── Real / simulated / not built
  { const s = slide("12 · HONESTY", "What is real, simulated, and not built yet", "Trust",
    "The guide asks us to identify any simulated integration clearly. This is that slide.");
    const cols = [["LuCircleCheck", "Real", TEAL, ["Aldar, DIB, Emirates NBD, CBD, GFH, Air Arabia, plus Apple, Microsoft, NVIDIA, Amazon and Alphabet", "67 pages read by the AI model; 2,777 cited facts", "59 working skills"]],
      ["LuFlaskConical", "Simulated (labelled)", VIOLET, ["Client FATIMA and her signed policy", "Tokenised tower TOK-PROP-001", "On the public demo, AI reading is shown from its log; it runs on the operator's machine"]],
      ["LuHammer", "Not built yet", MUTED, ["33 of 92 skills, each with its blocker shown", "Arabic/English Report Writer", "Reading token offering documents; licensed price data"]]];
    for (const [i, [ic, h, c, items]] of cols.entries()) {
      const x = 0.6 + i * 4.12, g = i + 1;
      glass(s, g, x, 1.95, 3.9, 4.75);
      await icon(s, g, ic, x + 0.3, 2.25, 0.8, c);
      T(s, g, h, { x: x + 0.3, y: 3.2, w: 3.3, h: 0.5, fontSize: 20, bold: true, color: c, fontFace: HEAD });
      T(s, g, items.map((t, k) => ({ text: t, options: { bullet: { code: "25CF" }, breakLine: k < items.length - 1 } })),
        { x: x + 0.3, y: 3.8, w: 3.35, h: 2.75, fontSize: 14, paraSpaceAfter: 8 });
    } }

  // 14 ── Business canvas
  { const s = slide("13 · BUSINESS MODEL", "Business model canvas", "Business",
    "Price is a hypothesis to test in customer conversations; no customer has agreed to it yet.");
    const cells = [["LuUsers", "Customers", "DIFC/ADGM boutique managers; family offices; later, private-bank desks"],
      ["LuGem", "Value", "Cited answers, policy breaches and token checks in seconds; a trail from figure to page"],
      ["LuCompass", "Channels", "Founder-led in DIFC/ADGM; compliance consultancies as partners; data platforms later"],
      ["LuCoins", "Revenue", "Per-firm subscription: AED 2,500 / 6,500 a month; enterprise from 25,000 (hypothesis)"],
      ["LuWallet", "Costs", "≈ AED 30k a month in year 1 (estimate); AI under 3% of the fee"],
      ["LuDatabase", "Key resources", "Evidence store; 59 tested skills; publish gate; graded test set"],
      ["LuRoute", "Key activities", "Keep UAE issuers read and current; extend policy rules"],
      ["LuHandshake", "Partners", "Model provider; licensed price-data vendor (next)"],
      ["LuChartBar", "Metrics", "Reviews per client per month; refusal accuracy; hours saved"]];
    for (const [i, [ic, h, b]] of cells.entries()) {
      const x = 0.6 + (i % 3) * 4.12, y = 1.95 + Math.floor(i / 3) * 1.6, g = i + 1, c = [GOLD, SKY, TEAL][Math.floor(i / 3)];
      glass(s, g, x, y, 3.95, 1.45);
      await icon(s, g, ic, x + 0.22, y + 0.2, 0.46, c);
      T(s, g, h, { x: x + 0.82, y: y + 0.2, w: 2.9, h: 0.46, fontSize: 15, bold: true, color: c, fontFace: HEAD, valign: "middle" });
      T(s, g, b, { x: x + 0.22, y: y + 0.75, w: 3.55, h: 0.65, fontSize: 12, color: INK });
    } }

  // 15 ── Unit economics
  { const s = slide("14 · UNIT ECONOMICS", "Read once. Every later answer is free.", "Business",
    "Human time is an estimate: 5–10 minutes a page to find, transcribe and cross-check figures. SANAD's time is measured from the page ledger. Prices: Anthropic list, November 2026.");
    glass(s, 1, 0.6, 1.95, 6.8, 4.75);
    T(s, 1, "Hours to read and check 45 pages", { x: 0.88, y: 2.12, w: 6.3, h: 0.42, fontSize: 18, bold: true, color: GOLD, fontFace: HEAD });
    s.addChart(pres.charts.BAR, [{ name: "Hours", labels: ["A person (estimate)", "SANAD's AI reader (measured)"], values: [5.75, 0.48] }], {
      x: 0.8, y: 2.6, w: 6.4, h: 3.4, barDir: "bar", chartColors: [GREY, GOLD], invertedColors: [GREY, GOLD], varyColors: true, barGapWidthPct: 45,
      showValue: true, dataLabelPosition: "outEnd", dataLabelColor: INK, dataLabelFontSize: 14, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0.0\" h\"",
      catAxisLabelColor: INK, catAxisLabelFontSize: 13, catAxisLabelFontFace: "+mn-lt", valAxisHidden: true, catAxisLineShow: false,
      valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, objectName: "g2|hours chart" });
    T(s, 2, "A person: 4–7½ hours (midpoint shown). SANAD: 38 s a page median.", { x: 0.88, y: 6.1, w: 6.3, h: 0.4, fontSize: 12, color: MUTED });
    [["$0.07–0.11", "per page read (estimate from measured tokens)", GOLD, "LuFileText"], ["$1–2", "per company per reporting period", SKY, "LuBuilding2"], ["$0", "per goal run: no AI calls after reading", TEAL, "LuSparkles"]]
      .forEach(([b, l, c, ic], i) => {
        const y = 1.95 + i * 1.6, g = 3 + i;
        glass(s, g, 7.7, y, 5.03, 1.45);
        T(s, g, b, { x: 7.98, y: y + 0.15, w: 3.6, h: 0.75, fontSize: 32, bold: true, color: c, fontFace: HEAD, valign: "middle" });
        T(s, g, l, { x: 7.98, y: y + 0.9, w: 4.5, h: 0.42, fontSize: 13, color: MUTED });
      });
    for (const [i, ic] of ["LuFileText", "LuBuilding2", "LuSparkles"].entries()) await icon(s, 3 + i, ic, 11.95, 1.95 + i * 1.6 + 0.22, 0.56, [GOLD, SKY, TEAL][i]); }

  // 16 ── Margins and worst case
  { const s = slide("15 · VIABILITY", "High margins, fast payback, survives a bad year", "Business",
    "All estimates, from BUSINESS.md 7c. Gross margin = price minus AI reading, hosting and support. Acquisition cost = year-1 sales budget AED 35,000 / 11 customers. Worst case: prices 40% lower and half the customers.");
    [["93–95%", "gross margin on the Boutique plan (estimate)", TEAL], ["1.4", "months to earn back the cost of winning a customer (estimate)", GOLD],
     ["12", "Boutique customers to break even (base case)", SKY], ["22", "to break even in the worst case: under 3% of ~790 firms", VIOLET]]
      .forEach(([b, l, c], i) => stat(s, i + 1, 0.6 + i * 3.08, 1.95, 2.88, 1.95, b, l, c));
    const cards = [["LuRocket", "1 · Direct", "Founder-led in DIFC and ADGM, opening with a free 60-day pilot on one anonymised client policy", GOLD],
      ["LuHandshake", "2 · Partners", "Compliance consultancies that help firms answer the DFSA suitability review reach exactly our buyers", SKY],
      ["LuLandmark", "3 · Licence", "No advice given: start on a DIFC Innovation Licence (~USD 1,500 a year, reported); DFSA testing licence USD 5,000 if needed", TEAL]];
    for (const [i, [ic, h, b, c]] of cards.entries()) {
      const x = 0.6 + i * 4.12, g = 5 + i;
      glass(s, g, x, 4.15, 3.92, 2.55);
      await icon(s, g, ic, x + 0.25, 4.35, 0.55, c);
      T(s, g, h, { x: x + 0.95, y: 4.35, w: 2.8, h: 0.55, fontSize: 17, bold: true, color: c, fontFace: HEAD, valign: "middle" });
      T(s, g, b, { x: x + 0.25, y: 5.05, w: 3.45, h: 1.55, fontSize: 13.5 });
    } }

  // 17 ── Competitors
  { const s = slide("16 · COMPETITION", "Where SANAD sits among the alternatives", "Business",
    "Clerent launched in DIFC around 7 Dec 2026 (Zawya, FF News). BridgeWise: Bloomberg Law, Finextra. Aveni: Dealroom. AlphaSense prices from Vendr and CostBench estimates.");
    const rows = [["Alternative", "What it does", "SANAD's difference"],
      ["AlphaSense, Hebbia, Rogo", "AI research over filings for analysts and bankers", "Adds the client's policy and suitability; refuses without evidence"],
      ["Clerent (DIFC, Dec 2026)", "Governed AI across the client lifecycle, incl. recommendations", "Checks the evidence behind holdings; refuses, never recommends"],
      ["BridgeWise (DIFC; $21m, Emirates NBD)", "AI stock ratings in many languages", "Checks a client's holdings against that client's policy"],
      ["Aveni (UK; £12m)", "Drafts suitability reports from conversations", "Checks the evidence in filings; UAE-first"],
      ["WealthAi (London)", "Compliance monitoring; suitability agent not yet live", "Built for UAE regulators; reads the filings"],
      ["CUSP Wealth", "UAE robo-adviser for retail investors", "Serves the adviser, not the end investor"],
      ["Excel + an analyst", "Today's real competitor", "Seconds instead of hours, with an audit trail"]];
    s.addTable(rows.map((r, i) => r.map((t, j) => ({ text: t, options: { bold: i === 0 || j === 0, color: i === 0 ? GOLD : j === 2 ? TEAL : INK, fill: { color: i === 0 ? TBL_H : TBL_R } } }))),
      tableOpts({ x: 0.6, y: 1.95, w: 12.13, colW: [3.3, 4.2, 4.63], fontSize: 13.5, rowH: 0.58, objectName: "g1|table" })); }

  // 18 ── Close
  { const s = slide("17 · GROWTH", "UAE, then the GCC, then the world", "Close",
    "Close on the line: AI reads, code calculates, people decide. Ask the judges to try the live demo themselves.", "SANAD Content A");
    const steps = [["2027 · UAE", "DIFC + ADGM: free 60-day pilots, then Boutique and Professional plans. Break-even at 12 Boutique customers", GOLD],
      ["2028 · GCC", "Saudi Arabia, Bahrain, Qatar: Arabic filings and Sharia screens are the edge", TEAL],
      ["2029+ · World", "Global filings and funds; 16,544 US registered advisers alone", SKY]];
    s.addShape(pres.shapes.LINE, { x: 2.57, y: 2.25, w: 8.24, h: 0, line: { color: GOLD, transparency: 45, width: 1.5, dashType: "dash" }, objectName: "g1|timeline" });
    steps.forEach(([h, b, c], i) => {
      const x = 0.6 + i * 4.12, g = 2 + i;
      s.addShape(pres.shapes.OVAL, { x: x + 1.76, y: 2.03, w: 0.44, h: 0.44, fill: { color: c }, line: { color: NAVY, width: 3 }, objectName: `g${g}|dot` });
      glass(s, g, x, 2.75, 3.95, 1.95);
      T(s, g, h, { x: x + 0.28, y: 2.95, w: 3.4, h: 0.5, fontSize: 20, bold: true, color: c, fontFace: HEAD });
      T(s, g, b, { x: x + 0.28, y: 3.5, w: 3.4, h: 1.4, fontSize: 14 });
    });
    T(s, 5, "AI reads · code calculates · people decide", { x: 0.6, y: 5.05, w: 12.13, h: 0.75, fontSize: 30, bold: true, italic: true, color: GOLD, fontFace: HEAD, align: "center", valign: "middle" });
    T(s, 6, "Try the live demo: the link is in the README · Not investment advice", { x: 0.6, y: 5.95, w: 12.13, h: 0.4, fontSize: 14, color: MUTED, align: "center" }); }

  const out = process.argv[2] || "SANAD-deck.pptx";
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("wrote", out);
})().catch(e => { console.error(e); process.exit(1); });
