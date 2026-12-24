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
GOLD_DEEP = "#A8915F"      # gold dark enough to read on ivory
IVORY = "#F5F3EE"
CARD = "#FFFFFF"
EMERALD = "#153E3B"
INK = "#14202A"
MUTED = "#5E6670"
RULE = "#E7E2D8"
OK = "#2E7D5B"
WARN = "#B26B00"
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
  --shadow:0 1px 2px rgba(16,24,32,.05), 0 4px 14px rgba(16,24,32,.04);
}}
html {{font-size:17px}}
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button {{font-family:var(--sans)}}
.stApp {{background:var(--ivory); color:var(--ink)}}
.block-container {{max-width:1120px; padding-top:2.6rem; padding-bottom:5rem}}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {{display:none !important}}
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
[data-testid="stElementContainer"]:has(.brand) {{order:1; padding:0 12px}}
[data-testid="stSidebarNav"] {{order:2; padding-top:6px}}
[data-testid="stElementContainer"]:has(.rail-end) {{order:3; margin-top:auto}}
[data-testid="stSidebarNavLink"] {{border-radius:8px; margin:3px 12px; padding:10px 14px}}
[data-testid="stSidebarNavLink"] span {{color:#C9CDD2 !important; font-size:1rem}}
[data-testid="stSidebarNavLink"]:hover {{background:#1a252f}}
[data-testid="stSidebarNavLink"][aria-current="page"] {{background:#1e2b36; box-shadow:inset 3px 0 0 var(--gold)}}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{color:#fff !important; font-weight:600}}
[data-testid="stSidebarNavSeparator"] {{display:none}}
.brand {{padding:8px 16px 22px}}
.brand .word {{font-family:var(--serif); font-size:34px; font-weight:600; color:var(--gold) !important; letter-spacing:.06em}}
.brand .ar {{font-family:var(--serif); font-size:24px; color:var(--gold) !important; opacity:.8; margin-left:8px}}
.brand .tag {{font-size:13px; color:#8d97a0 !important; margin-top:4px; line-height:1.4}}
.rail-foot {{margin:18px 22px 24px; font-size:13px; color:#8d97a0 !important; line-height:1.5}}
.rail-foot b {{color:#C9CDD2 !important; font-weight:600}}

/* ── page header ─────────────────────────────────────────────── */
.page-title {{font-family:var(--serif); font-size:46px; font-weight:600; color:var(--ink); line-height:1.08; margin:0 0 8px}}
.page-intro {{color:var(--muted); font-size:1.06rem; max-width:640px; margin-bottom:28px; line-height:1.55}}
.section-h {{font-size:1.15rem; font-weight:600; color:var(--ink); margin:34px 0 12px}}
.section-h small {{font-weight:400; color:var(--muted); font-size:.9rem; margin-left:8px}}

/* ── surfaces ────────────────────────────────────────────────── */
.card {{background:var(--card); border-radius:14px; padding:22px 24px; box-shadow:var(--shadow); margin-bottom:14px}}
.card h4 {{margin:0 0 6px; font-size:1.12rem; font-weight:600; color:var(--ink)}}
.card p {{margin:0; color:var(--muted); font-size:.97rem; line-height:1.55}}
.hero {{background:var(--card); border-radius:16px; padding:28px 30px; box-shadow:var(--shadow); margin-bottom:18px}}
.hero .big, .hero-in .big {{font-family:var(--serif); font-size:34px; font-weight:600; line-height:1.15}}
.hero .sub, .hero-in .sub {{color:var(--muted); margin-top:6px; font-size:1rem}}
/* Bordered containers are given a key starting "card"; Streamlit adds it as a class. */
[class*="st-key-card"] {{border:0 !important; border-radius:14px !important; background:var(--card) !important;
  box-shadow:var(--shadow); padding:22px 24px !important}}

/* ── metrics ─────────────────────────────────────────────────── */
.metric {{background:var(--card); border-radius:14px; padding:20px 22px; box-shadow:var(--shadow); height:100%}}
.metric .l {{font-size:.92rem; color:var(--muted); display:flex; align-items:center; gap:6px}}
.metric .v {{font-size:40px; font-weight:600; color:var(--ink); line-height:1.1; margin-top:8px; font-variant-numeric:tabular-nums}}
.metric .v small {{font-size:18px; color:var(--muted); font-weight:500}}
.metric .s {{font-size:.9rem; color:var(--muted); margin-top:4px}}
.metric.ok .v {{color:var(--ok)}} .metric.warn .v {{color:var(--warn)}} .metric.bad .v {{color:var(--bad)}}
.tip {{display:inline-flex; width:17px; height:17px; border-radius:50%; border:1px solid #c9c3b6; color:var(--muted);
  font-size:11px; align-items:center; justify-content:center; cursor:help; font-style:normal}}

/* ── status ──────────────────────────────────────────────────── */
.st {{display:inline-flex; align-items:center; gap:6px; font-size:.82rem; font-weight:600; padding:3px 11px; border-radius:999px;
  white-space:nowrap}}
.st:before {{content:""; width:7px; height:7px; border-radius:50%; background:currentColor}}
.st.ok {{color:var(--ok); background:#E8F3EC}} .st.warn {{color:var(--warn); background:#FBF1E0}}
.st.bad {{color:var(--bad); background:#FBE9E7}} .st.info {{color:var(--info); background:#E8EFF5}}
.st.neutral {{color:var(--muted); background:#EFECE6}}
.label {{display:inline-block; font-size:.8rem; font-weight:600; padding:2px 10px; border-radius:999px;
  background:#EFECE6; color:#4a4f55; margin-right:6px}}
.label.gold {{background:#F3EBDA; color:#6d5a2e}}

/* ── lists, timeline ─────────────────────────────────────────── */
.list {{background:var(--card); border-radius:14px; box-shadow:var(--shadow); padding:4px 22px}}
.row {{display:flex; gap:16px; align-items:center; padding:15px 0; border-bottom:1px solid var(--rule)}}
.row:last-child {{border-bottom:0}}
.row .t {{font-size:.88rem; color:var(--muted); min-width:110px}}
.row .b {{flex:1; font-size:1rem}} .row .b small {{display:block; color:var(--muted); font-size:.9rem; margin-top:3px}}
.kv {{display:grid; grid-template-columns:170px 1fr; gap:10px 18px; font-size:1rem}}
.kv .k {{color:var(--muted)}}
.timeline {{border-left:2px solid var(--rule); margin-left:12px; padding-left:24px}}
.step {{position:relative; background:var(--card); border-radius:12px; padding:16px 20px; margin-bottom:10px; box-shadow:var(--shadow)}}
.step .dot {{position:absolute; left:-33px; top:20px; width:16px; height:16px; border-radius:50%; border:3px solid var(--ivory)}}
.step .top {{display:flex; gap:10px; align-items:center; flex-wrap:wrap}}
.step .who {{font-weight:600}} .step .act {{color:var(--ink)}}
.step .meta {{margin-left:auto; display:flex; gap:10px; align-items:center}}
.step .res {{font-size:1rem; margin-top:6px}}
.step .why {{color:var(--muted); font-size:.9rem; margin-top:4px}}
.step details {{margin-top:8px}} .step summary {{cursor:pointer; color:var(--emerald); font-size:.9rem; font-weight:600}}
.step details ul {{padding-left:20px; margin:6px 0}} .step details li {{font-size:.9rem; margin:3px 0}}
.code {{font-family:ui-monospace,Consolas,monospace; font-size:.8rem; background:#F0EDE6; color:#3d434a; border-radius:6px; padding:2px 7px}}
.ms {{font-size:.82rem; color:var(--muted)}}
.outcome {{border-radius:14px; padding:22px 24px; margin:14px 0; background:var(--card); box-shadow:var(--shadow)}}
.outcome .k {{font-size:.82rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase}}
.outcome .v {{font-size:1.3rem; font-weight:500; margin-top:6px; line-height:1.45}}
.outcome.ok {{background:#EEF6F1}} .outcome.ok .k {{color:var(--ok)}}
.outcome.warn {{background:#FBF4E8}} .outcome.warn .k {{color:var(--warn)}}
.outcome.bad {{background:#FBEFED}} .outcome.bad .k {{color:var(--bad)}}
.empty {{border-radius:14px; padding:34px; text-align:center; color:var(--muted); background:var(--card); box-shadow:var(--shadow)}}
.empty b {{display:block; color:var(--ink); font-size:1.05rem; margin-bottom:6px}}
.note {{font-size:.92rem; color:var(--muted); line-height:1.55}}
.bars .bar {{display:grid; grid-template-columns:1fr 110px 34px; gap:12px; align-items:center; padding:7px 0}}
.bars .track {{background:#EFECE6; height:8px; border-radius:4px; overflow:hidden}}
.bars .fill {{background:var(--emerald); height:100%; border-radius:4px; display:block}}
.bars .n {{text-align:right; color:var(--muted); font-variant-numeric:tabular-nums}}
.agent-card {{background:var(--card); border-radius:14px; padding:18px 20px 14px; box-shadow:var(--shadow); margin-bottom:8px}}
.agent-card .n {{font-weight:600; font-size:1.05rem; display:flex; gap:8px; align-items:center}}
.agent-card .d {{color:var(--muted); font-size:.92rem; margin:6px 0 10px; line-height:1.5; height:4.5em; overflow:hidden;
  display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical}}
.swatch {{width:10px; height:10px; border-radius:50%; display:inline-block; flex:none}}

/* ── controls ────────────────────────────────────────────────── */
.stButton>button, .stDownloadButton>button, [data-testid="stFormSubmitButton"]>button {{border-radius:10px; font-weight:600;
  border:1px solid #DDD7CB; background:var(--card); color:var(--ink); padding:.55rem 1.2rem; min-height:44px}}
.stButton>button:hover, .stDownloadButton>button:hover {{border-color:var(--emerald); color:var(--emerald)}}
.stButton>button[kind="primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{background:var(--emerald); border-color:var(--emerald); color:#fff}}
.stButton>button[kind="primary"]:hover {{background:#0f2f2c; color:#fff}}
.stTabs [data-baseweb="tab-list"] {{gap:28px; border-bottom:1px solid var(--rule)}}
.stTabs [data-baseweb="tab"] {{padding:10px 0; height:auto; color:var(--muted); background:transparent}}
.stTabs [data-baseweb="tab"] p {{font-size:1rem}}
.stTabs [aria-selected="true"] {{color:var(--ink) !important; box-shadow:inset 0 -2px 0 var(--gold-deep)}}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{display:none}}
[data-testid="stDataFrame"] {{border-radius:14px; overflow:hidden; box-shadow:var(--shadow); background:var(--card)}}
[data-testid="stExpander"] {{border:0; border-radius:12px; background:#FAF8F4}}
[data-testid="stExpander"] summary p {{font-size:.95rem; font-weight:600}}
[data-baseweb="select"] > div, [data-baseweb="input"] > div, .stTextInput input, .stTextArea textarea {{border-radius:10px !important;
  background:var(--card) !important}}
div[role="dialog"] {{border-radius:16px}}

@media (max-width: 760px) {{
  html {{font-size:16px}} .page-title {{font-size:34px}} .kv {{grid-template-columns:1fr}}
  .row {{flex-direction:column; align-items:flex-start; gap:4px}} .step .meta {{margin-left:0}} .metric .v {{font-size:32px}}
  .hero-in .big {{font-size:27px}}
}}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
