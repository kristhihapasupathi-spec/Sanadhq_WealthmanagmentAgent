"""Design tokens and the one stylesheet.

Quiet authority, but easy to use: an obsidian navigation rail and brand, a
light ivory workspace with white cards, generous type and spacing, a serif
only for the identity and page titles, and a friendly sans for everything an
operator reads. Champagne gold marks the brand and the selected place; it
never stands in for a status. Status has its own colours and always a word.
Definitions live in hover tips, so the screen carries one idea at a time.
"""

from __future__ import annotations

import streamlit as st

OBSIDIAN = "#101820"
CHARCOAL = "#202C36"
GOLD = "#D8C5A0"
GOLD_DEEP = "#857043"      # 4.3:1 on ivory: focus rings and tab marks meet WCAG 1.4.11 (3:1)
IVORY = "#F5F3EE"
CARD = "#FFFFFF"
EMERALD = "#153E3B"
INK = "#14202A"
MUTED = "#5E6670"
RULE = "#E7E2D8"
OK = "#276E50"            # 5.4:1 on its chip
WARN = "#935700"          # 5.2:1 on its chip
BAD = "#B42318"
INFO = "#3F6B8E"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Inter:wght@400;500;600;700&display=swap');
:root {{
  --obsidian:{OBSIDIAN}; --charcoal:{CHARCOAL}; --gold:{GOLD}; --gold-deep:{GOLD_DEEP}; --ivory:{IVORY};
  --card:{CARD}; --emerald:{EMERALD}; --ink:{INK}; --muted:{MUTED}; --rule:{RULE};
  --ok:{OK}; --warn:{WARN}; --bad:{BAD}; --info:{INFO};
  --serif:'Cormorant Garamond', Georgia, serif; --sans:Inter, -apple-system, 'Segoe UI', system-ui, sans-serif;
  --nums:lining-nums tabular-nums;
  --shadow:0 1px 2px rgba(16,24,32,.05), 0 0.235rem 0.824rem rgba(16,24,32,.04);
}}
/* The root size follows the window, so the app reads the same on a laptop, a large monitor or a
   zoomed-out browser: every size below is in rem. */
/* Width and height both count, so a wide but short window is not blown up. */
html {{font-size:clamp(16px, min(calc(0.8vw + 4px), calc(1.65vh + 4px)), 64px)}}
[data-testid="stSidebar"] {{min-width:17rem !important; max-width:17rem !important; width:17rem !important}}
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button {{font-family:var(--sans)}}
.stApp {{background:var(--ivory); color:var(--ink)}}
.block-container {{max-width:92rem !important; padding:2.4rem 3.2rem 4rem !important}}
#MainMenu, footer, [data-testid="stToolbarActions"], [data-testid="stAppDeployButton"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] {{display:none !important}}
/* The toolbar stays: on a phone it holds the only button that opens the menu. */
/* ...but the strip itself is invisible and must not catch clicks meant for the page under it. */
header[data-testid="stHeader"], [data-testid="stToolbar"] {{pointer-events:none}}
[data-testid="stExpandSidebarButton"] {{pointer-events:auto}}
[data-testid="stExpandSidebarButton"] {{background:var(--obsidian) !important; border-radius:0.6rem; box-shadow:var(--shadow);
  padding:0.3rem 0.75rem 0.3rem 0.5rem !important; gap:0.25rem; height:auto !important; width:auto !important}}
[data-testid="stExpandSidebarButton"] span {{color:#F3F0EA !important}}
[data-testid="stExpandSidebarButton"]::after {{content:"Menu"; color:#F3F0EA; font-family:var(--sans); font-size:.9rem; font-weight:600}}
header[data-testid="stHeader"] {{background:transparent}}
.stMarkdown p, .stMarkdown li {{font-size:1rem; line-height:1.6}}
a {{color:var(--emerald)}}
:focus-visible {{outline:2px solid var(--gold-deep) !important; outline-offset:2px}}

/* ── navigation rail ─────────────────────────────────────────── */
[data-testid="stSidebar"] {{background:var(--obsidian); border-right:0}}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] div {{color:#C9CDD2}}
[data-testid="stSidebarContent"] {{display:flex; flex-direction:column}}
[data-testid="stSidebarHeader"] {{order:0; height:auto; padding-bottom:0}}
[data-testid="stSidebarUserContent"], [data-testid="stSidebarUserContent"] *:has(.brand):has(.rail-end) {{display:contents}}
[data-testid="stElementContainer"]:has(.brand) {{order:1; padding:0 0.706rem}}
[data-testid="stSidebarNav"] {{order:2; padding-top:0.353rem}}
[data-testid="stElementContainer"]:has(.rail-end) {{order:3; margin-top:auto}}
[data-testid="stSidebarNavLink"] {{border-radius:0.471rem; margin:3px 0.706rem; padding:0.588rem 0.824rem}}
[data-testid="stSidebarNavLink"] span {{color:#C9CDD2 !important; font-size:1rem}}
[data-testid="stSidebarNavLink"]:hover {{background:#1a252f}}
[data-testid="stSidebarNavLink"][aria-current="page"] {{background:#1e2b36; box-shadow:inset 3px 0 0 var(--gold)}}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{color:#fff !important; font-weight:600}}
[data-testid="stSidebarNavSeparator"] {{display:none}}
.brand {{white-space:nowrap; padding:0.471rem 0.941rem 1.294rem}}
.brand .mark {{width:2.35rem; height:2.35rem; vertical-align:-0.55rem; margin-right:0.55rem; color:var(--gold); filter:drop-shadow(0 0 5px rgba(227,176,75,.45))}}
.brand .word {{font-family:var(--serif); font-size:2rem; font-weight:600; color:var(--gold) !important; letter-spacing:.06em}}
.brand .ar {{font-family:var(--serif); font-size:1.412rem; color:var(--gold) !important; opacity:.8; margin-left:0.471rem}}
.brand .tag {{font-size:0.765rem; color:#8d97a0 !important; margin-top:0.235rem; line-height:1.4}}
.rail-foot {{margin:1rem 1.2rem 2rem; font-size:0.765rem; color:#8d97a0 !important; line-height:1.5}}
.rail-foot b {{color:#C9CDD2 !important; font-weight:600}}

/* ── page header ─────────────────────────────────────────────── */
.page-title {{font-variant-numeric:lining-nums; font-family:var(--serif); font-size:2.706rem; font-weight:600; color:var(--ink); line-height:1.08; margin:0 0 0.471rem}}
.page-intro {{color:var(--muted); font-size:1.06rem; max-width:37.647rem; margin-bottom:1.647rem; line-height:1.55}}
.section-h {{font-size:1.15rem; font-weight:600; color:var(--ink); margin:2rem 0 0.706rem}}
.section-h small {{font-weight:400; color:var(--muted); font-size:.9rem; margin-left:0.471rem}}

/* ── surfaces ────────────────────────────────────────────────── */
.card {{background:var(--card); border-radius:0.824rem; padding:1.294rem 1.412rem; box-shadow:var(--shadow); margin-bottom:0.824rem}}
.card h4 {{margin:0 0 0.353rem; font-size:1.12rem; font-weight:600; color:var(--ink)}}
.card p {{margin:0; color:var(--muted); font-size:.97rem; line-height:1.55}}
.hero {{background:var(--card); border-radius:0.941rem; padding:1.647rem 1.765rem; box-shadow:var(--shadow); margin-bottom:1.059rem}}
.hero .big, .hero-in .big {{font-variant-numeric:lining-nums; font-family:var(--serif); font-size:2rem; font-weight:600; line-height:1.15}}
.hero .sub, .hero-in .sub {{color:var(--muted); margin-top:0.353rem; font-size:1rem}}
/* Bordered containers are given a key starting "card"; Streamlit adds it as a class. */
[class*="st-key-card"] {{border:0 !important; border-radius:0.824rem !important; background:var(--card) !important;
  box-shadow:var(--shadow); padding:1.294rem 1.412rem !important}}

/* ── metrics ─────────────────────────────────────────────────── */
.metric {{background:var(--card); border-radius:0.824rem; padding:1.176rem 1.294rem; box-shadow:var(--shadow); height:100%}}
.metric .l {{font-size:.92rem; color:var(--muted); display:flex; align-items:center; gap:0.353rem}}
.metric .v {{font-size:2.353rem; font-weight:600; color:var(--ink); line-height:1.1; margin-top:0.471rem; font-variant-numeric:tabular-nums}}
.metric .v small {{font-size:1.059rem; color:var(--muted); font-weight:500}}
.metric .s {{font-size:.9rem; color:var(--muted); margin-top:0.235rem}}
.metric.ok .v {{color:var(--ok)}} .metric.warn .v {{color:var(--warn)}} .metric.bad .v {{color:var(--bad)}}
.tip {{display:inline-flex; width:1rem; height:1rem; border-radius:50%; border:1px solid #c9c3b6; color:var(--muted);
  font-size:0.647rem; align-items:center; justify-content:center; cursor:help; font-style:normal}}

/* ── status ──────────────────────────────────────────────────── */
.st {{display:inline-flex; align-items:center; gap:0.353rem; font-size:.82rem; font-weight:600; padding:3px 0.647rem; border-radius:58.765rem;
  white-space:nowrap}}
.st:before {{content:""; width:0.412rem; height:0.412rem; border-radius:50%; background:currentColor}}
.st.ok {{color:var(--ok); background:#E8F3EC}} .st.warn {{color:var(--warn); background:#FBF1E0}}
.st.bad {{color:var(--bad); background:#FBE9E7}} .st.info {{color:var(--info); background:#E8EFF5}}
.st.neutral {{color:var(--muted); background:#EFECE6}}
.label {{display:inline-block; font-size:.8rem; font-weight:600; padding:2px 0.588rem; border-radius:58.765rem;
  background:#EFECE6; color:#4a4f55; margin-right:0.353rem}}
.label.gold {{background:#F3EBDA; color:#6d5a2e}}

/* ── lists, timeline ─────────────────────────────────────────── */
.list {{background:var(--card); border-radius:0.824rem; box-shadow:var(--shadow); padding:0.235rem 1.294rem}}
.row {{display:flex; gap:0.941rem; align-items:center; padding:0.882rem 0; border-bottom:1px solid var(--rule)}}
.row:last-child {{border-bottom:0}}
.row .t {{font-size:.88rem; color:var(--muted); min-width:6.471rem}}
.row .b {{flex:1; font-size:1rem}} .row .b small {{display:block; color:var(--muted); font-size:.9rem; margin-top:3px}}
.kv {{display:grid; grid-template-columns:10rem 1fr; gap:0.588rem 1.059rem; font-size:1rem}}
.kv .k {{color:var(--muted)}}
.timeline {{border-left:2px solid var(--rule); margin-left:0.706rem; padding-left:1.412rem}}
.step {{position:relative; background:var(--card); border-radius:0.706rem; padding:0.941rem 1.176rem; margin-bottom:0.588rem; box-shadow:var(--shadow)}}
.step .dot {{position:absolute; left:-33px; top:1.176rem; width:0.941rem; height:0.941rem; border-radius:50%; border:3px solid var(--ivory)}}
.step .top {{display:flex; gap:0.588rem; align-items:center; flex-wrap:wrap}}
.step .who {{font-weight:600}} .step .act {{color:var(--ink)}}
.step .meta {{margin-left:auto; display:flex; gap:0.588rem; align-items:center}}
.step .res {{font-size:1rem; margin-top:0.353rem}}
.step .why {{color:var(--muted); font-size:.9rem; margin-top:0.235rem}}
.step details {{margin-top:0.471rem}} .step summary {{cursor:pointer; color:var(--emerald); font-size:.9rem; font-weight:600}}
.step details ul {{padding-left:1.176rem; margin:0.353rem 0}} .step details li {{font-size:.9rem; margin:3px 0}}
.code {{font-family:ui-monospace,Consolas,monospace; font-size:.8rem; background:#F0EDE6; color:#3d434a; border-radius:0.353rem; padding:2px 0.412rem}}
.ms {{font-size:.82rem; color:var(--muted)}}
.outcome {{border-radius:0.824rem; padding:1.294rem 1.412rem; margin:0.824rem 0; background:var(--card); box-shadow:var(--shadow)}}
.outcome .k {{font-size:.82rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase}}
.outcome .v {{font-size:1.3rem; font-weight:500; margin-top:0.353rem; line-height:1.45}}
.outcome.ok {{background:#EEF6F1}} .outcome.ok .k {{color:var(--ok)}}
.outcome.warn {{background:#FBF4E8}} .outcome.warn .k {{color:var(--warn)}}
.outcome.bad {{background:#FBEFED}} .outcome.bad .k {{color:var(--bad)}}
.empty {{border-radius:0.824rem; padding:2rem; text-align:center; color:var(--muted); background:var(--card); box-shadow:var(--shadow)}}
.empty b {{display:block; color:var(--ink); font-size:1.05rem; margin-bottom:0.353rem}}
.note {{font-size:.92rem; color:var(--muted); line-height:1.55}}
.demo-bar {{background:#FBF3E2; border:1px solid #E7D3A8; color:#5C4A24; border-radius:.6rem; padding:.55rem .9rem;
  font-size:.86rem; line-height:1.45; margin:0 0 1rem}}
.demo-bar b {{color:#3D2F12; margin-right:.35rem}}
.legal-foot {{margin:2.5rem 0 .5rem; padding-top:1rem; border-top:1px solid var(--rule); font-size:.8rem;
  color:var(--muted); line-height:1.55; max-width:62rem}}
.legal-foot b {{color:var(--ink)}}
.tag-fict {{display:inline-block; font-size:.72rem; font-weight:600; letter-spacing:.02em; padding:.08rem .45rem;
  border-radius:.4rem; background:#F1ECE2; color:#6B5A3A; border:1px solid #E1D6C2; vertical-align:middle; margin-left:.35rem}}
.bars .bar {{display:grid; grid-template-columns:1fr 6.471rem 2rem; gap:0.706rem; align-items:center; padding:0.412rem 0}}
.bars .track {{background:#EFECE6; height:0.471rem; border-radius:0.235rem; overflow:hidden}}
.bars .fill {{background:var(--emerald); height:100%; border-radius:0.235rem; display:block}}
.bars .n {{text-align:right; color:var(--muted); font-variant-numeric:tabular-nums}}
.agent-card {{background:var(--card); border-radius:0.824rem; padding:1.059rem 1.176rem 0.824rem; box-shadow:var(--shadow); margin-bottom:0.471rem}}
.agent-card .n {{font-weight:600; font-size:1.05rem; display:flex; gap:0.471rem; align-items:center}}
.agent-card .d {{color:var(--muted); font-size:.92rem; margin:0.353rem 0 0.588rem; line-height:1.5; height:4.5em; overflow:hidden;
  display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical}}
.swatch {{width:0.588rem; height:0.588rem; border-radius:50%; display:inline-block; flex:none}}

/* ── tables (HTML, so they scale with the text) */
.tbl-wrap {{background:var(--card); border-radius:0.824rem; box-shadow:var(--shadow); overflow:auto; margin-bottom:0.8rem}}
.tbl {{width:100%; border-collapse:collapse; font-size:.92rem}}
.tbl th {{text-align:left; font-weight:600; color:var(--muted); font-size:.82rem; padding:.75rem 1rem; border-bottom:1px solid var(--rule);
  position:sticky; top:0; background:var(--card)}}
.tbl td {{padding:.7rem 1rem; border-bottom:1px solid var(--rule); vertical-align:top}}
.tbl tr:last-child td {{border-bottom:0}}
.tbl td.num {{text-align:right; font-variant-numeric:tabular-nums}}

/* Long button labels wrap instead of being cut off. */
.stButton button p, .stButton button div {{white-space:normal !important; overflow:visible !important; text-overflow:clip !important;
  line-height:1.3}}
/* Agent cards: the button sits inside the card. */
[class*="st-key-card-ag"] {{padding:1.1rem 1.2rem !important; gap:.6rem}}
[class*="st-key-card-ag"] .agent-card {{box-shadow:none; padding:0 0 .5rem; margin:0; border-radius:0}}

/* Section title with its link on the same line, so paired columns line up. */
.sec-row {{display:flex; align-items:baseline; justify-content:space-between; margin:2rem 0 .7rem}}
.sec-row .section-h {{margin:0}}
.sec-row a {{font-size:.92rem; font-weight:600; color:var(--emerald); text-decoration:none}}
.sec-row a:hover {{text-decoration:underline}}

/* ── controls ────────────────────────────────────────────────── */
.stButton>button, .stDownloadButton>button, [data-testid="stFormSubmitButton"]>button {{border-radius:0.588rem; font-weight:600;
  border:1px solid #DDD7CB; background:var(--card); color:var(--ink); padding:.55rem 1.2rem; min-height:2.588rem}}
.stButton>button:hover, .stDownloadButton>button:hover {{border-color:var(--emerald); color:var(--emerald)}}
.stButton>button[kind="primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{background:var(--emerald); border-color:var(--emerald); color:#fff}}
.stButton>button[kind="primary"]:hover {{background:#0f2f2c; color:#fff}}
.stTabs [data-baseweb="tab-list"] {{gap:1.647rem; border-bottom:1px solid var(--rule)}}
.stTabs [data-baseweb="tab"] {{padding:0.588rem 0; height:auto; color:var(--muted); background:transparent}}
.stTabs [data-baseweb="tab"] p {{font-size:1rem}}
.stTabs [aria-selected="true"] {{color:var(--ink) !important; box-shadow:inset 0 -2px 0 var(--gold-deep)}}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{display:none}}
[data-testid="stDataFrame"] {{border-radius:0.824rem; overflow:hidden; box-shadow:var(--shadow); background:var(--card)}}
[data-testid="stExpander"] {{border:0; border-radius:0.706rem; background:#FAF8F4}}
[data-testid="stExpander"] summary p {{font-size:.95rem; font-weight:600}}
[data-baseweb="select"] > div, [data-baseweb="input"] > div, .stTextInput input, .stTextArea textarea {{border-radius:0.588rem !important;
  background:var(--card) !important}}
div[role="dialog"] {{border-radius:0.941rem}}

/* people who ask their device for less motion get none */
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{animation-duration:.01ms !important; animation-iteration-count:1 !important;
    transition-duration:.01ms !important; scroll-behavior:auto !important}}
}}
/* Windows high-contrast: keep chips and cards outlined when backgrounds are dropped */
@media (forced-colors: active) {{
  .st, .metric, .card, .tbl-wrap, .demo-bar {{border:1px solid CanvasText}}
}}

@media (max-width: 760px) {{
  html {{font-size:15px}}
  .block-container {{padding:3.6rem 0.85rem 3rem !important}}
  .hero, .card, .metric, .outcome, .list, .agent-card {{padding-left:1rem; padding-right:1rem}}
  /* metric cards two to a row instead of one long column */
  [data-testid="stHorizontalBlock"]:has(.metric) {{flex-wrap:wrap !important; gap:0.6rem !important; row-gap:0.6rem !important}}
  [data-testid="stHorizontalBlock"]:has(.metric) .metric {{margin:0}}
  /* Streamlit pulls each text block up by 1rem; next to a wrapped card that overlaps the row below */
  [data-testid="stMarkdownContainer"]:has(> .metric) {{margin-bottom:0 !important}}
  [data-testid="stHorizontalBlock"]:has(.metric) > [data-testid="stColumn"] {{flex:1 1 calc(50% - 0.3rem) !important;
    min-width:calc(50% - 0.3rem) !important; width:calc(50% - 0.3rem) !important}}
  .metric {{padding:0.9rem 0.95rem}}
  /* tables: figures stay on one line and the table scrolls sideways */
  .tbl {{font-size:.86rem}}
  .tbl th, .tbl td {{padding:.55rem .7rem}}
  .tbl td:not(:first-child), .tbl th {{white-space:nowrap}}
  .tbl td:first-child {{min-width:7.5rem}}
  .tbl-wrap {{-webkit-overflow-scrolling:touch}}
  .stTabs [data-baseweb="tab-list"] {{gap:1rem; overflow-x:auto}}
  [data-testid="stIFrame"] {{height:85vh !important}} .page-title {{font-size:2rem}} .kv {{grid-template-columns:1fr}}
  .row {{flex-direction:column; align-items:flex-start; gap:0.235rem}} .step .meta {{margin-left:0}} .metric .v {{font-size:1.6rem}}
  .hero-in .big {{font-size:1.588rem}}
}}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
