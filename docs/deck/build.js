// SANAD pitch deck in the Submission Guide's order (cover, 12 slides, thank-you). Build: node build.js out.pptx, then python animate.py out.pptx
// Needs pptxgenjs, sharp, qrcode, react, react-dom, react-icons (NODE_PATH to them). Every object is named "g<N>|...": animate.py
// fades group N up in order when the slide opens (title and eyebrow are group 0).
const pptxgen = require("pptxgenjs");
const sharp = require("sharp");
const QRCode = require("qrcode");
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

  // The official order (Submission Guide, "Recommended pitch structure"): cover, twelve content
  // slides, thank-you. The 2-minute demo video is embedded on slide 4, as the guide requires.
  const APP = "sanad-uae.streamlit.app";
  const bullets = (items, code = "25CF") => items.map((t, k) => ({ text: t, options: { bullet: { code }, breakLine: k < items.length - 1 } }));
  const tag = (s, g, x, y, text, c) => pill(s, g, x, y, Math.max(1.1, text.length * 0.095 + 0.4), text, c, { fontSize: 9 });

  // 0 ── Cover
  { const s = slide(null, "SANAD", "Opening",
    "COVER (about 10 s). 'I'm Kristhiha. This is SANAD, which means support, and also the chain of evidence behind a hadith. It is a team of AI agents that proves every holding a UAE wealth manager puts in front of a client.'", "SANAD Hero");
    pill(s, 0, 0.8, 1.35, 4.7, "CREATE AI AGENTS CHAMPIONSHIP · DUBAI", GOLD);
    T(s, 0, "سند", { x: 5.05, y: 1.95, w: 2.3, h: 1.45, fontSize: 64, bold: true, color: GOLD, valign: "middle", rtlMode: true });
    T(s, 1, "The proof behind every holding a UAE wealth manager shows a client", { x: 0.8, y: 3.45, w: 7.0, h: 1.1, fontSize: 26, color: INK, fontFace: HEAD });
    T(s, 2, "AI reads · code calculates · people decide", { x: 0.8, y: 4.6, w: 7.6, h: 0.45, fontSize: 20, italic: true, color: GOLD });
    [["14", "AI agents"], ["2,777", "cited facts"], ["844", "tests passing"]].forEach(([n, l], i) => {
      const x = 0.8 + i * 2.35;
      glass(s, 3 + i, x, 5.35, 2.15, 1.05);
      T(s, 3 + i, n, { x: x + 0.22, y: 5.45, w: 1.8, h: 0.5, fontSize: 24, bold: true, color: [GOLD, TEAL, SKY][i], fontFace: HEAD });
      T(s, 3 + i, l, { x: x + 0.22, y: 5.94, w: 1.8, h: 0.35, fontSize: 12, color: MUTED });
    });
    T(s, 6, "Kristhiha Pasupathi · Founder · January 2027", { x: 0.8, y: 6.75, w: 6, h: 0.35, fontSize: 13, color: MUTED }); }

  // 1 ── Business concept & agent
  { const s = slide("01 · BUSINESS CONCEPT", "A research desk for wealth managers who don't have one", "Establish the need",
    "SLIDE 1 (about 20 s). 'SANAD is a subscription service for wealth managers in DIFC and ADGM. Its agents read company filings, check every holding against the policy the client signed, and stop anything they cannot prove. A person always makes the final call.'");
    solid(s, 1, 0.6, 1.95, 5.2, 4.75, GOLD);
    await icon(s, 1, "LuBriefcase", 0.9, 2.2, 0.7, NAVY, false);
    T(s, 1, "The business", { x: 0.9, y: 3.0, w: 4.6, h: 0.5, fontSize: 22, bold: true, color: NAVY, fontFace: HEAD });
    T(s, 1, "A monthly subscription for DIFC and ADGM wealth managers, from AED 2,500 a month for a 5-adviser firm (price to be tested).", { x: 0.9, y: 3.55, w: 4.6, h: 1.2, fontSize: 15, color: NAVY });
    T(s, 1, "The agent", { x: 0.9, y: 4.8, w: 4.6, h: 0.5, fontSize: 22, bold: true, color: NAVY, fontFace: HEAD });
    T(s, 1, "14 agents read filings, check holdings against the client's signed policy, and refuse what they cannot prove.", { x: 0.9, y: 5.3, w: 4.6, h: 1.2, fontSize: 15, color: NAVY });
    T(s, 2, "A real example", { x: 6.1, y: 1.95, w: 6.6, h: 0.45, fontSize: 18, bold: true, color: GOLD, fontFace: HEAD });
    const ex = [["LuMessageSquare", "The adviser asks", "Is Client FATIMA's portfolio still inside her signed policy?", INK],
      ["LuBookOpen", "SANAD reads and checks", "Aldar's net debt to EBITDA: 0.98x, from 4 figures, each tied to its page. All 12 policy limits retested.", SKY],
      ["LuUserCheck", "A person decides", "2 limits broken, 2 to watch, 3 unknown. The adviser signs off or sends it back.", TEAL]];
    for (const [i, [ic, h, b, c]] of ex.entries()) {
      const y = 2.5 + i * 1.42, g = 3 + i;
      glass(s, g, 6.1, y, 6.63, 1.28);
      await icon(s, g, ic, 6.32, y + 0.3, 0.68, c);
      T(s, g, h, { x: 7.22, y: y + 0.14, w: 5.3, h: 0.42, fontSize: 16, bold: true, color: c, fontFace: HEAD });
      T(s, g, b, { x: 7.22, y: y + 0.56, w: 5.35, h: 0.66, fontSize: 13.5 });
    }
    T(s, 6, "FATIMA is a fictional test client. Aldar's figures are real.", { x: 6.1, y: 6.8, w: 6.6, h: 0.3, fontSize: 11, color: MUTED }); }

  // 2 ── Problem & solution
  { const s = slide("02 · PROBLEM & SOLUTION", "Hours of reading for every review. No trail to the page.", "Establish the need",
    "SLIDE 2 (about 20 s). 'Today an analyst reads 200-page reports by hand and copies figures into a spreadsheet. Checking 45 pages takes a person 4 to 7 and a half hours, and nobody can trace a figure back to its page. SANAD reads a page in 38 seconds, cites every figure, and refuses when the evidence is missing.' Sources: DFSA suitability review (Waystone, Dear SEO letter 28 Nov 2025); 72% from AdvisoryAI survey of 150+ UK advisers, Oct 2025. Human time is an estimate; SANAD's is measured.");
    const side = (g, x, head, c, ic, items) => { glass(s, g, x, 1.95, 5.95, 4.0); return (async () => {
      await icon(s, g, ic, x + 0.3, 2.15, 0.62, c);
      T(s, g, head, { x: x + 1.1, y: 2.15, w: 4.6, h: 0.62, fontSize: 20, bold: true, color: c, fontFace: HEAD, valign: "middle" });
      T(s, g, bullets(items), { x: x + 0.3, y: 2.95, w: 5.4, h: 2.9, fontSize: 15, paraSpaceAfter: 9 }); })(); };
    await side(1, 0.6, "Today", CORAL, "LuFileText", ["An analyst reads 200-page reports by hand, for every company a client holds",
      "4–7½ hours to find and check figures on 45 pages (estimate)", "No trail from a figure to its page; compliance re-checks everything",
      "72% of advisers spend 1–7 hours on one suitability report (UK survey)"]);
    await side(2, 6.78, "With SANAD", TEAL, "LuSparkles", ["Reads a page in 38 seconds (measured median)",
      "Every figure carries its document, page and quote", "Tests the client's signed policy limit by limit",
      "Refuses and names the missing figures instead of guessing"]);
    T(s, 2, [{ text: "45 pages: ", options: { color: MUTED } }, { text: "4–7½ hours → about 30 minutes", options: { bold: true, color: TEAL } }],
      { x: 7.08, y: 5.15, w: 5.4, h: 0.55, fontSize: 18, fontFace: HEAD });
    solid(s, 3, 0.6, 6.12, 12.13, 0.62, GOLD);
    T(s, 3, [{ text: "Why now:  ", options: { bold: true } }, { text: "the DFSA is reviewing suitability at UAE firms in 2026, and tokenised property brings new claims to check." }],
      { x: 0.85, y: 6.12, w: 11.7, h: 0.62, fontSize: 15, color: NAVY, valign: "middle" }); }

  // 3 ── Customers & market
  { const s = slide("03 · CUSTOMERS & MARKET", "First customers: boutiques without a research team", "Establish the need",
    "SLIDE 3 (about 20 s). 'Our first customer is a boutique wealth manager in DIFC or ADGM: about 5 advisers, the same suitability duty as a private bank, and no research team. The adviser uses SANAD; the firm pays; the managing partner or CIO decides. There are about 790 such managers; we estimate 260 advise private clients.' Sources: DIFC H1 2026 (592), ADGM Q3 2026 (199), Grand View Research (USD 12bn by 2030). The one-third share is our assumption, unverified.");
    const rings = [["TAM", "USD 12bn", "global wealth-management software by 2030 (Grand View Research)", SKY, 4.6],
      ["SAM", "~790", "wealth and asset managers in DIFC (592) and ADGM (199), 2026", GOLD, 3.35],
      ["SOM", "~260", "of them advising private clients (estimate). Goal: 43 customers by end 2028", TEAL, 2.1]];
    rings.forEach(([k, n, l, c, d], i) => {
      const cx = 2.85, cy = 4.35, g = 1 + i;
      s.addShape(pres.shapes.OVAL, { x: cx - d / 2, y: cy - d / 2 + (4.6 - d) / 2 - 0.05, w: d, h: d, fill: { color: c, transparency: 86 - i * 4 }, line: { color: c, width: 1.25 }, objectName: `g${g}|ring` });
    });
    T(s, 1, "TAM  USD 12bn", { x: 0.95, y: 2.25, w: 3.8, h: 0.4, fontSize: 15, bold: true, color: SKY, align: "center" });
    T(s, 2, "SAM  ~790 firms", { x: 0.95, y: 3.4, w: 3.8, h: 0.4, fontSize: 15, bold: true, color: GOLD, align: "center" });
    T(s, 3, "SOM\n~260", { x: 1.85, y: 4.55, w: 2.0, h: 0.9, fontSize: 20, bold: true, color: TEAL, align: "center", valign: "middle", fontFace: HEAD });
    const who = [["LuUser", "Uses it", "Adviser and compliance officer", INK], ["LuWallet", "Pays", "The firm", GOLD], ["LuGavel", "Decides", "Managing partner or CIO", SKY]];
    who.forEach(([ic, h, b, c], i) => { const x = 6.4 + i * 2.15, g = 4;
      glass(s, g, x, 1.95, 2.0, 1.6);
      T(s, g, h.toUpperCase(), { x: x + 0.2, y: 2.1, w: 1.7, h: 0.35, fontSize: 11, bold: true, color: c, charSpacing: 3 });
      T(s, g, b, { x: x + 0.2, y: 2.5, w: 1.65, h: 0.95, fontSize: 14 }); });
    glass(s, 5, 6.4, 3.75, 6.33, 2.95);
    await icon(s, 5, "LuUserRound", 6.65, 3.95, 0.7, GOLD);
    T(s, 5, "Ideal first customer", { x: 7.55, y: 3.95, w: 5, h: 0.4, fontSize: 17, bold: true, color: GOLD, fontFace: HEAD });
    T(s, 5, "Managing partner of a 5-adviser DIFC boutique", { x: 7.55, y: 4.35, w: 5, h: 0.35, fontSize: 13, color: MUTED });
    T(s, 5, bullets(["Same suitability duty as a private bank, no research team", "DFSA review under way: needs a trail a regulator can follow", "Clients now offered tokenised property and global shares"]),
      { x: 6.65, y: 4.9, w: 5.9, h: 1.7, fontSize: 14, paraSpaceAfter: 6 }); }

  // 4 ── How the agent works + demo video
  { const s = slide("04 · HOW THE AGENT WORKS", "Live demo: one goal in, a cited answer out", "Show evidence",
    "SLIDE 4: PLAY THE 2-MINUTE DEMO VIDEO HERE (it is part of the 6 minutes). Insert > Video > This Device, then fit it inside the gold frame. After it ends, one line: 'Everything you just saw is live at sanad-uae.streamlit.app.'");
    glass(s, 1, 0.6, 1.95, 7.9, 4.75, { line: { color: GOLD, transparency: 30, width: 1.5, dashType: "dash" } });
    s.addShape(pres.shapes.OVAL, { x: 3.9, y: 3.15, w: 1.3, h: 1.3, fill: { color: GOLD }, line: { color: GOLD, width: 0 }, objectName: "g1|play" });
    await icon(s, 1, "LuPlay", 4.25, 3.5, 0.6, NAVY, false);
    T(s, 1, "2-minute demo video", { x: 0.6, y: 4.65, w: 7.9, h: 0.45, fontSize: 20, bold: true, align: "center", fontFace: HEAD });
    T(s, 1, "Screen recording of the live app · webcam in the corner · sample data labelled", { x: 0.6, y: 5.1, w: 7.9, h: 0.4, fontSize: 13, color: MUTED, align: "center" });
    const steps = [["LuTarget", "Trigger", "Adviser sets a goal", INK], ["LuRoute", "Plan", "Coordinator picks what evidence can answer", GOLD],
      ["LuBookOpen", "Read", "Filings Reader (AI) cites each page", SKY], ["LuCalculator", "Calculate", "Code, not AI, does the maths", TEAL],
      ["LuShieldCheck", "Gate", "Unproven figures are blocked", CORAL], ["LuUserCheck", "Approve", "A person signs off", GOLD]];
    for (const [i, [ic, h, b, c]] of steps.entries()) {
      const y = 1.95 + i * 0.8, g = 2 + i;
      glass(s, g, 8.75, y, 3.98, 0.7);
      await icon(s, g, ic, 8.9, y + 0.12, 0.46, c);
      T(s, g, h, { x: 9.5, y: y + 0.04, w: 3.1, h: 0.32, fontSize: 14, bold: true, color: c, fontFace: HEAD });
      T(s, g, b, { x: 9.5, y: y + 0.34, w: 3.15, h: 0.32, fontSize: 11.5, color: MUTED });
    }
    T(s, 8, `Try it: ${APP}`, { x: 0.6, y: 6.8, w: 7.9, h: 0.3, fontSize: 13, color: GOLD, align: "center" }); }

  // 5 ── Architecture & safety
  { const s = slide("05 · ARCHITECTURE & SAFETY", "AI only reads. Code calculates. A person decides.", "Show evidence",
    "SLIDE 5 (about 20 s). 'The AI model, Claude Opus 5.5, does one job: it reads filing pages and quotes them. Every calculation is ordinary code. Client data never reaches the model, and a test fails the build if it could. A figure without evidence is blocked, and nothing is published without a person's sign-off.'");
    const flow = [["Goal", INK], ["Coordinator", GOLD], ["Filings Reader\nClaude Opus 5.5", SKY], ["Evidence store\npage + quote", SKY], ["Analysts\ncode", TEAL], ["Publish gate", CORAL], ["Person\napproves", GOLD]];
    s.addShape(pres.shapes.LINE, { x: 1.2, y: 2.62, w: 11.0, h: 0, line: { color: GOLD, transparency: 50, width: 1.5, endArrowType: "triangle" }, objectName: "g1|flow" });
    flow.forEach(([t, c], i) => { const x = 0.6 + i * 1.75;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.05, w: 1.6, h: 1.15, rectRadius: 0.14, fill: { color: NAVY }, line: { color: c, width: 1.25 }, objectName: `g1|node${i}` });
      T(s, 1, t, { x, y: 2.05, w: 1.6, h: 1.15, fontSize: 12.5, bold: true, color: c, align: "center", valign: "middle" }); });
    T(s, 1, "The only AI step", { x: 4.1, y: 3.25, w: 1.6, h: 0.3, fontSize: 10.5, color: SKY, align: "center" });
    T(s, 1, "Human approval", { x: 11.1, y: 3.25, w: 1.6, h: 0.3, fontSize: 10.5, color: GOLD, align: "center" });
    const cols = [["LuLock", "Data & privacy", SKY, ["Client data never reaches the AI: a test enforces it", "Public demo stores nothing; personal data is refused", "Issuer filings are public; no real client data held"]],
      ["LuUserCheck", "Human oversight", GOLD, ["Each approval names who may decide it", "Reading budget spent only with approval (100-page cap)", "Every decision in a tamper-evident log"]],
      ["LuTriangleAlert", "When unsure", CORAL, ["Missing figure: refuse and name it", "Sources disagree: sent to a person", "Out of scope (insurers, other currencies): refused"]]];
    for (const [i, [ic, h, c, items]] of cols.entries()) {
      const x = 0.6 + i * 4.12, g = 2 + i;
      glass(s, g, x, 3.75, 3.92, 2.95);
      await icon(s, g, ic, x + 0.25, 3.92, 0.55, c);
      T(s, g, h, { x: x + 0.95, y: 3.92, w: 2.8, h: 0.55, fontSize: 17, bold: true, color: c, fontFace: HEAD, valign: "middle" });
      T(s, g, bullets(items), { x: x + 0.25, y: 4.6, w: 3.5, h: 2.0, fontSize: 13, paraSpaceAfter: 6 });
    } }

  // 6 ── Performance metrics
  { const s = slide("06 · PERFORMANCE", "Measured on real filings, failures included", "Show evidence",
    "SLIDE 6 (about 20 s). 'We graded 25 questions: 11 should be answered and 14 should be refused. SANAD got all 25 right; a system that answered everything would score 11. Reading costs 7 to 11 cents a page, once; every answer after that costs nothing. Here are bugs we found on real filings, and what we fixed.' Human time is an estimate; SANAD time and cost are measured. Hold-out test: 6.2% median miss vs 17.5% for 'same as last year', 70 figures.");
    [["25/25", "graded questions right: 11 answers + 14 correct refusals", TEAL], ["38 s", "median to read a page; a goal then runs in < 0.2 s", GOLD],
     ["$0.07–0.11", "per page, read once; $0 for every answer after", SKY], ["100%", "of published answers signed off by a person", VIOLET]]
      .forEach(([b, l, c], i) => stat(s, i + 1, 0.6 + i * 3.08, 1.95, 2.88, 1.9, b, l, c, 32));
    const rows = [["Failure found on real filings", "What we changed", "Retest"],
      ["The AI converted AED '000 to millions itself", "Units recorded as printed; no AI arithmetic", "✓"],
      ["26 'conflicts' were two different banks", "Every fact carries its company", "✓ 0"],
      ["Press-release rounding flagged as a contradiction", "Agree when printed ranges overlap", "✓ 16 pairs"],
      ["One company's dispute blocked every company", "Disputes scoped to their company", "✓"]];
    s.addTable(rows.map((r, i) => r.map((t, j) => ({ text: t, options: { bold: i === 0, color: i === 0 ? GOLD : j === 2 ? TEAL : INK, fill: { color: i === 0 ? TBL_H : TBL_R } } }))),
      tableOpts({ x: 0.6, y: 4.1, w: 12.13, colW: [5.2, 5.0, 1.93], fontSize: 13.5, rowH: 0.48, objectName: "g5|table" }));
    T(s, 6, "844 automated tests passing · forecast hold-out: 6.2% median miss vs 17.5% for 'same as last year'", { x: 0.6, y: 6.6, w: 12.13, h: 0.3, fontSize: 12, color: MUTED }); }

  // 7 ── User validation
  { const s = slide("07 · USER VALIDATION", "Four wealth managers told us what to fix. We built it.", "Show evidence",
    "SLIDE 7 (about 20 s). 'We interviewed four wealth managers. They told us the figures were hard to read, that they needed to see exactly which page and statement each number came from, how each holding is taxed, and who may approve what. Every one of those is now built and live in the app. Our next ten conversations test price and pilot interest.' Do not add quotes or ratings that were not recorded. Public demand evidence, if asked: DFSA suitability review (Waystone, Dear SEO letter 28 Nov 2025); Aveni £12m (Dealroom); BridgeWise $21m with Emirates NBD (Bloomberg Law). Full record: docs/validation/interview-feedback.json.");
    glass(s, 1, 0.6, 1.95, 3.6, 4.75);
    T(s, 1, "INTERVIEWED", { x: 0.88, y: 2.15, w: 3.1, h: 0.35, fontSize: 12, bold: true, color: GOLD, charSpacing: 3 });
    T(s, 1, "4", { x: 0.88, y: 2.55, w: 3.1, h: 1.1, fontSize: 72, bold: true, color: GOLD, fontFace: HEAD });
    T(s, 1, "wealth managers in the UAE", { x: 0.88, y: 3.7, w: 3.1, h: 0.45, fontSize: 16, bold: true });
    T(s, 1, "8 of their requests built and live in the app", { x: 0.88, y: 4.2, w: 3.1, h: 0.7, fontSize: 14, color: TEAL });
    T(s, 1, bullets(["Next: 10 more conversations", "We will test: price, and a free 60-day pilot", "Logged by role only, never names"]),
      { x: 0.88, y: 5.05, w: 3.15, h: 1.5, fontSize: 12.5, color: MUTED, paraSpaceAfter: 4 });
    const rows = [["They asked for", "What we changed", ""],
      ["Readable figures: unit, period, statement", "Values in words, beside the printed figure", "✓"],
      ["Which page and statement each number is from", "PDF page and printed page, statement named", "✓"],
      ["Explain look-alike documents and figures", "Comparison that never assumes why they differ", "✓"],
      ["How each holding is taxed for this client", "Tax view: taxable, exempt or uncertain, with sources", "✓"],
      ["Who may approve; firms kept apart; audit trail", "Roles, firm-separated clients, tamper-evident log", "✓"],
      ["Clear legal and privacy wording", "Not-advice, demo and AI notices on every page", "✓"]];
    s.addTable(rows.map((r, i) => r.map((t, j) => ({ text: t, options: { bold: i === 0, color: i === 0 ? GOLD : j === 2 ? TEAL : j === 1 ? INK : INK, fill: { color: i === 0 ? TBL_H : TBL_R } } }))),
      tableOpts({ x: 4.45, y: 1.95, w: 8.28, colW: [3.75, 3.98, 0.55], fontSize: 13, rowH: 0.62, objectName: "g2|table" }));
    T(s, 3, "Also from the interviews: clearer agent names, and a layout that works on phones. Full list in the app › Impact.", { x: 4.45, y: 6.45, w: 8.28, h: 0.3, fontSize: 11, color: MUTED }); }

  // 8 ── Differentiation & competition
  { const s = slide("08 · DIFFERENTIATION", "Others rate stocks or write reports. SANAD proves holdings.", "Show viability",
    "SLIDE 8 (about 20 s). 'Research tools like AlphaSense cost about 15 to 25 thousand dollars a seat and know nothing about the client. Clerent, launched in DIFC this month, makes recommendations; SANAD never does, it checks the evidence. Our edge: every page is read once and reused for every client, so the evidence compounds, and the method is built for the regulator.'");
    const rows = [["Today's option", "What it does", "What SANAD adds"],
      ["Excel + an analyst", "Today's real competitor", "Minutes instead of hours, with a trail to the page"],
      ["AlphaSense, Hebbia, Rogo", "AI research over filings, ~$15–25k a seat", "The client's own policy; refuses without evidence"],
      ["Clerent (DIFC, Dec 2026)", "AI across the client lifecycle, incl. recommendations", "Checks evidence behind holdings; never recommends"],
      ["BridgeWise (Emirates NBD)", "AI stock ratings, incl. Arabic", "Judges a client's holdings against that client's policy"],
      ["Aveni (UK, £12m)", "Drafts suitability reports from conversations", "Checks the filings; UAE-first"]];
    s.addTable(rows.map((r, i) => r.map((t, j) => ({ text: t, options: { bold: i === 0 || j === 0, color: i === 0 ? GOLD : j === 2 ? TEAL : INK, fill: { color: i === 0 ? TBL_H : TBL_R } } }))),
      tableOpts({ x: 0.6, y: 1.95, w: 8.1, colW: [2.45, 2.85, 2.8], fontSize: 12.5, rowH: 0.72, objectName: "g1|table" }));
    const moats = [["LuDatabase", "Evidence compounds", "Each page read once, reused for every client", TEAL],
      ["LuLanguages", "UAE depth", "Arabic + English filings, Sharia screens, sukuk", GOLD],
      ["LuLock", "Built for the regulator", "Refuses, cites, logs every decision", CORAL],
      ["LuTrendingUp", "Track record", "Forecasts frozen 9 Dec 2026, scored openly", VIOLET]];
    for (const [i, [ic, h, b, c]] of moats.entries()) {
      const y = 1.95 + i * 1.2, g = 2 + i;
      glass(s, g, 8.95, y, 3.78, 1.08);
      await icon(s, g, ic, 9.1, y + 0.25, 0.56, c);
      T(s, g, h, { x: 9.8, y: y + 0.1, w: 2.85, h: 0.4, fontSize: 14.5, bold: true, color: c, fontFace: HEAD });
      T(s, g, b, { x: 9.8, y: y + 0.5, w: 2.85, h: 0.52, fontSize: 12, color: MUTED });
    } }

  // 9 ── Revenue model
  { const s = slide("09 · REVENUE MODEL", "A firm subscription. AI costs under 3% of the fee.", "Show viability",
    "SLIDE 9 (about 20 s). 'Firms pay a monthly subscription: Boutique at 2,500 dirhams, Professional at 6,500, Enterprise from 25,000. Prices are a hypothesis until customers confirm them. Reading a company costs 1 to 2 dollars a reporting period, so AI stays under 3% of the fee. We break even at 12 Boutique customers, or 22 in a bad year.' All projections are estimates (BUSINESS.md 7c).");
    const rows = [["Plan", "Price a month", "For"],
      ["Boutique", "AED 2,500", "Up to 5 advisers · 25 companies kept current"],
      ["Professional", "AED 6,500", "Up to 20 advisers · 75 companies · Sharia screens"],
      ["Enterprise", "From AED 25,000", "Private banks · private deployment"]];
    s.addTable(rows.map((r, i) => r.map((t, j) => ({ text: t, options: { bold: i === 0 || j < 2, color: i === 0 ? GOLD : j === 1 ? TEAL : INK, fill: { color: i === 0 ? TBL_H : TBL_R } } }))),
      tableOpts({ x: 0.6, y: 1.95, w: 7.2, colW: [1.8, 1.9, 3.5], fontSize: 14, rowH: 0.62, objectName: "g1|table" }));
    T(s, 1, "Prices are a hypothesis: no customer has agreed to them yet. Free 60-day pilot first.", { x: 0.6, y: 4.55, w: 7.2, h: 0.35, fontSize: 12, color: MUTED });
    glass(s, 2, 0.6, 5.05, 7.2, 1.65);
    T(s, 2, "Cost per task (measured)", { x: 0.85, y: 5.15, w: 6.7, h: 0.4, fontSize: 16, bold: true, color: GOLD, fontFace: HEAD });
    T(s, 2, bullets(["One page read: $0.07–0.11 · one company per period: $1–2", "One answer, client review or token check: $0, no AI call", "A Boutique customer: AED 31–61 a month of AI, under 3% of the fee"]),
      { x: 0.85, y: 5.55, w: 6.8, h: 1.1, fontSize: 13, paraSpaceAfter: 3 });
    [["93–95%", "gross margin, Boutique (estimate)", TEAL], ["12", "Boutique customers to break even (estimate)", GOLD], ["22", "in the worst case: under 3% of ~790 firms", VIOLET]]
      .forEach(([b, l, c], i) => stat(s, 3 + i, 8.1, 1.95 + i * 1.6, 4.63, 1.45, b, l, c, 30)); }

  // 10 ── Go-to-market
  { const s = slide("10 · GO-TO-MARKET", "Founder-led in DIFC and ADGM, with a free pilot", "Show viability",
    "SLIDE 10 (about 15 s). 'We start founder-led in DIFC and ADGM, through the SP Jain alumni network and DIFC FinTech Hive events, with a free 60-day pilot on one anonymised client policy. Compliance consultancies that help firms answer the DFSA review are our partners. The year-one sales budget is 35,000 dirhams.' Targets are plans, not results.");
    const q = [["Q1 2027", "10 conversations · 3 free pilots", "SP Jain and alumni networks, DIFC FinTech Hive, direct outreach", GOLD],
      ["Q2 2027", "2 compliance-consultancy partners", "They already serve firms facing the DFSA suitability review", SKY],
      ["Q3 2027", "First paid conversions", "Pilots convert to Boutique; DIFC Innovation Licence applied for", TEAL],
      ["Q4 2027", "8 Boutique + 3 Professional", "≈ AED 0.47m a year in recurring revenue (estimate)", VIOLET]];
    s.addShape(pres.shapes.LINE, { x: 1.6, y: 2.25, w: 10.1, h: 0, line: { color: GOLD, transparency: 45, width: 1.5, dashType: "dash" }, objectName: "g1|timeline" });
    q.forEach(([h, m, b, c], i) => { const x = 0.6 + i * 3.08, g = 2 + i;
      s.addShape(pres.shapes.OVAL, { x: x + 1.22, y: 2.03, w: 0.44, h: 0.44, fill: { color: c }, line: { color: NAVY, width: 3 }, objectName: `g${g}|dot` });
      glass(s, g, x, 2.75, 2.88, 2.6);
      T(s, g, h, { x: x + 0.22, y: 2.9, w: 2.5, h: 0.45, fontSize: 18, bold: true, color: c, fontFace: HEAD });
      T(s, g, m, { x: x + 0.22, y: 3.38, w: 2.5, h: 0.7, fontSize: 14, bold: true });
      T(s, g, b, { x: x + 0.22, y: 4.1, w: 2.5, h: 1.15, fontSize: 12.5, color: MUTED }); });
    glass(s, 6, 0.6, 5.6, 12.13, 1.1);
    T(s, 6, [{ text: "Channels: ", options: { bold: true, color: GOLD } }, { text: "direct founder sales · compliance consultancies · later, data platforms such as BridgeWise.   " },
      { text: "Budget: ", options: { bold: true, color: GOLD } }, { text: "AED 35,000 for year-one sales (estimate)." }],
      { x: 0.85, y: 5.6, w: 11.7, h: 1.1, fontSize: 14.5, valign: "middle" }); }

  // 11 ── Roadmap
  { const s = slide("11 · ROADMAP", "From working prototype to a live pilot by the Grand Finale", "Show viability",
    "SLIDE 11 (about 15 s). 'Built today: the agents, 11 companies read, a tax view and the publish gate. Next: real sign-in, the commercial AI licence and 3 pilots. By the Grand Finale in May, one firm using SANAD on its own clients, then the DIFC licence and a pre-seed round of about 500 thousand dollars after 5 paying customers.'");
    const ph = [["Built", "Today", "14 agents · 11 companies · 2,777 cited facts · tax view · publish gate", TEAL],
      ["Q1 2027", "Pilot-ready", "Real sign-in · commercial AI terms · lawyer's answers · 3 pilots", GOLD],
      ["May 2027", "Grand Finale", "One firm live on its own client policies · forecasts scored", SKY],
      ["H2 2027", "Licensed", "DIFC Innovation Licence · 5 paying customers · top 50 global holdings", VIOLET],
      ["2028", "GCC", "Pre-seed ≈ USD 500k · Saudi Arabia, Bahrain, Qatar · Arabic report writer", CORAL]];
    ph.forEach(([w, h, b, c], i) => { const x = 0.6 + i * 2.46, g = 1 + i;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.95, w: 2.3, h: 0.55, rectRadius: 0.27, fill: { color: c, transparency: i ? 80 : 0 }, line: { color: c, width: 1 }, objectName: `g${g}|phase` });
      T(s, g, w, { x, y: 1.95, w: 2.3, h: 0.55, fontSize: 14, bold: true, color: i ? c : NAVY, align: "center", valign: "middle" });
      glass(s, g, x, 2.7, 2.3, 2.6);
      T(s, g, h, { x: x + 0.2, y: 2.85, w: 1.95, h: 0.45, fontSize: 17, bold: true, color: c, fontFace: HEAD });
      T(s, g, b, { x: x + 0.2, y: 3.35, w: 1.95, h: 1.9, fontSize: 14.5 }); });
    glass(s, 6, 0.6, 5.55, 12.13, 1.15);
    T(s, 6, [{ text: "What we need: ", options: { bold: true, color: GOLD } }, { text: "a UAE lawyer and a tax adviser to review scope, a licensed price-data source, a second engineer, and pilot firms." }],
      { x: 0.85, y: 5.55, w: 11.7, h: 1.15, fontSize: 15, valign: "middle" }); }

  // 12 ── Founder & team
  { const s = slide("12 · FOUNDER & TEAM", "Built end to end by a founder who knows enterprise systems", "Show viability",
    "SLIDE 12 (about 15 s). PERSONALISE: add one true sentence on why this problem matters to you. 'I'm a Global MBA student at SP Jain and a former Deloitte Salesforce developer. I built SANAD end to end. What I need next is a UAE wealth-management practitioner as adviser, regulatory counsel, and a second engineer.' Add teammates and a photo if you have them.");
    glass(s, 1, 0.6, 1.95, 3.6, 4.75);
    s.addShape(pres.shapes.OVAL, { x: 1.4, y: 2.25, w: 2.0, h: 2.0, fill: { color: GOLD, transparency: 85 }, line: { color: GOLD, width: 1.25, dashType: "dash" }, objectName: "g1|photo" });
    T(s, 1, "Photo", { x: 1.4, y: 2.25, w: 2.0, h: 2.0, fontSize: 13, color: MUTED, align: "center", valign: "middle" });
    T(s, 1, "Kristhiha Pasupathi", { x: 0.8, y: 4.45, w: 3.2, h: 0.45, fontSize: 18, bold: true, color: GOLD, fontFace: HEAD, align: "center" });
    T(s, 1, "Founder · product, AI and engineering", { x: 0.8, y: 4.9, w: 3.2, h: 0.4, fontSize: 13, color: MUTED, align: "center" });
    const cards = [["LuGraduationCap", "Global MBA, SP Jain", "Business strategy, finance and the UAE market", GOLD],
      ["LuCode", "Former Deloitte Salesforce developer", "Enterprise systems with audit trails and access control", SKY],
      ["LuHammer", "Built SANAD end to end", "14 agents, 844 tests, a live app and an office dashboard", TEAL]];
    for (const [i, [ic, h, b, c]] of cards.entries()) {
      const y = 1.95 + i * 1.05, g = 2 + i;
      glass(s, g, 4.45, y, 8.28, 0.92);
      await icon(s, g, ic, 4.62, y + 0.17, 0.58, c);
      T(s, g, h, { x: 5.4, y: y + 0.08, w: 7.2, h: 0.4, fontSize: 15.5, bold: true, color: c, fontFace: HEAD });
      T(s, g, b, { x: 5.4, y: y + 0.48, w: 7.2, h: 0.38, fontSize: 13, color: MUTED });
    }
    glass(s, 5, 4.45, 5.15, 8.28, 1.55);
    T(s, 5, "Gaps we will fill next", { x: 4.7, y: 5.25, w: 7.8, h: 0.4, fontSize: 15.5, bold: true, color: CORAL, fontFace: HEAD });
    T(s, 5, "A UAE wealth-management practitioner as adviser · regulatory counsel · a second engineer", { x: 4.7, y: 5.7, w: 7.8, h: 0.85, fontSize: 14 }); }

  // 13 ── Thank you
  { const s = slide("THANK YOU", "Try SANAD yourself", "Close",
    "CLOSE (about 10 s). 'AI reads, code calculates, people decide. Please try SANAD at sanad-uae.streamlit.app. We are looking for three DIFC or ADGM firms for a free pilot. Thank you.'", "SANAD Content A");
    const qr = await QRCode.toString(`https://${APP}`, { type: "svg", margin: 1, color: { dark: "#070B1AFF", light: "#F4F1EAFF" } });
    s.addImage({ data: await png(qr, 600, 600), x: 9.55, y: 1.95, w: 3.18, h: 3.18, objectName: "g3|qr", altText: `QR code linking to ${APP}` });
    T(s, 3, "Scan to open the live app", { x: 9.55, y: 5.2, w: 3.18, h: 0.35, fontSize: 12, color: MUTED, align: "center" });
    T(s, 1, "AI reads. Code calculates. People decide.", { x: 0.6, y: 2.0, w: 8.6, h: 1.1, fontSize: 30, bold: true, italic: true, color: GOLD, fontFace: HEAD, valign: "middle" });
    T(s, 2, [{ text: "Live app:  ", options: { bold: true } }, { text: APP, options: { color: GOLD } }], { x: 0.6, y: 3.4, w: 8.6, h: 0.5, fontSize: 20 });
    T(s, 2, "Public demo with sample data · no sign-in needed · not investment advice", { x: 0.6, y: 3.95, w: 8.6, h: 0.4, fontSize: 14, color: MUTED });
    solid(s, 4, 0.6, 4.85, 8.6, 1.3, GOLD);
    T(s, 4, [{ text: "Our ask:  ", options: { bold: true } }, { text: "three DIFC or ADGM firms for a free 60-day pilot, and introductions to compliance consultancies." }],
      { x: 0.9, y: 4.85, w: 8.1, h: 1.3, fontSize: 17, color: NAVY, valign: "middle" }); }

  const out = process.argv[2] || "SANAD-deck.pptx";
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("wrote", out);
})().catch(e => { console.error(e); process.exit(1); });
