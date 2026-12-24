"""Design tokens and the one stylesheet.

Quiet authority: an obsidian navigation rail and brand, a warm ivory workspace,
thin rules, a serif only for the identity and page titles, and a legible sans
for everything an operator reads all day. Champagne gold marks the brand and
the selected place; it never stands in for a status. Status has its own
colours, and every status also carries a word, never colour alone.
"""

from __future__ import annotations

import streamlit as st

OBSIDIAN = "#101820"
CHARCOAL = "#202C36"
GOLD = "#D8C5A0"
GOLD_DEEP = "#A8915F"      # gold dark enough to read on ivory
IVORY = "#F0EEE8"
PAPER = "#FBFAF7"          # panels on the ivory workspace
EMERALD = "#153E3B"
INK = "#14202A"
MUTED = "#5E6670"
RULE = "#D9D4C9"
OK = "#2E7D5B"
WARN = "#B26B00"
BAD = "#B42318"
INFO = "#3F6B8E"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Inter:wght@400;500;600;700&display=swap');
:root {{
  --obsidian:{OBSIDIAN}; --charcoal:{CHARCOAL}; --gold:{GOLD}; --gold-deep:{GOLD_DEEP}; --ivory:{IVORY};
  --paper:{PAPER}; --emerald:{EMERALD}; --ink:{INK}; --muted:{MUTED}; --rule:{RULE};
  --ok:{OK}; --warn:{WARN}; --bad:{BAD}; --info:{INFO};
  --serif:'Cormorant Garamond', Georgia, serif; --sans:Inter, -apple-system, 'Segoe UI', system-ui, sans-serif;
}}
html, body, [class*="css"], .stMarkdown, button, input, select, textarea {{font-family:var(--sans)}}
.stApp {{background:var(--ivory); color:var(--ink)}}
.block-container {{max-width:1240px; padding-top:1.4rem; padding-bottom:4rem}}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {{display:none !important}}
header[data-testid="stHeader"] {{background:transparent}}
p, li, .stMarkdown {{font-size:15px; line-height:1.55}}
h2, h3 {{font-family:var(--sans) !important; font-weight:600 !important; color:var(--ink); letter-spacing:-.01em}}
h3 {{font-size:18px !important}}
a {{color:var(--emerald)}}
:focus-visible {{outline:2px solid var(--gold-deep) !important; outline-offset:2px}}

/* ── navigation rail ─────────────────────────────────────────── */
[data-testid="stSidebar"] {{background:var(--obsidian); border-right:1px solid #1c2731}}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] div {{color:#C9CDD2}}
[data-testid="stSidebarContent"] {{display:flex; flex-direction:column}}
[data-testid="stSidebarHeader"] {{order:0; height:auto; padding-bottom:0}}
/* Brand above the navigation, the note below it: flatten the user-content wrappers so each
   element can be ordered among the sidebar's own children. */
[data-testid="stSidebarUserContent"], [data-testid="stSidebarUserContent"] *:has(.brand):has(.rail-end) {{display:contents}}
[data-testid="stElementContainer"]:has(.brand) {{order:1; padding:0 12px}}
[data-testid="stSidebarNav"] {{order:2; padding-top:4px}}
[data-testid="stElementContainer"]:has(.rail-end) {{order:3; margin-top:auto}}
[data-testid="stSidebarNavLink"] {{border-radius:4px; margin:1px 8px; padding:7px 12px}}
[data-testid="stSidebarNavLink"] span {{color:#C9CDD2 !important; font-size:14.5px}}
[data-testid="stSidebarNavLink"]:hover {{background:#18232d}}
[data-testid="stSidebarNavLink"][aria-current="page"] {{background:#1b2832; box-shadow:inset 2px 0 0 var(--gold)}}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{color:#fff !important; font-weight:600}}
[data-testid="stSidebarNavSeparator"] {{border-color:#24313c}}
[data-testid="stSidebarNavItems"] header, [data-testid="stNavSectionHeader"] {{color:#7f8a94 !important; font-size:11px !important;
  letter-spacing:.12em; text-transform:uppercase}}
.brand {{padding:6px 18px 18px; border-bottom:1px solid #24313c; margin:0 -8px 8px}}
.brand .word {{font-family:var(--serif); font-size:30px; font-weight:600; color:var(--gold) !important; letter-spacing:.06em}}
.brand .ar {{font-family:var(--serif); font-size:22px; color:var(--gold) !important; opacity:.8; margin-left:6px}}
.brand .tag {{font-size:11.5px; color:#8d97a0 !important; letter-spacing:.04em; margin-top:2px}}
.rail-foot {{margin:18px 18px 22px; font-size:12px; color:#8d97a0 !important; line-height:1.5; padding:12px 10px 0; border-top:1px solid #24313c}}
.rail-foot b {{color:#C9CDD2 !important; font-weight:600}}

/* ── page header ─────────────────────────────────────────────── */
.crumbs {{font-size:12.5px; color:var(--muted); letter-spacing:.02em}}
.crumbs span {{margin:0 6px; color:#a39f95}}
.page-title {{font-family:var(--serif); font-size:40px; font-weight:600; color:var(--ink); line-height:1.1; margin:4px 0 6px}}
.page-intro {{color:var(--muted); font-size:15.5px; max-width:780px; margin-bottom:6px}}
.rule {{border:0; border-top:1px solid var(--rule); margin:14px 0 20px}}
.section-h {{font-size:13px; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin:22px 0 10px}}

/* ── surfaces ────────────────────────────────────────────────── */
.panel {{background:var(--paper); border:1px solid var(--rule); border-radius:6px; padding:16px 18px; margin-bottom:12px}}
.panel h4 {{margin:0 0 4px; font-size:15.5px; font-weight:600; color:var(--ink)}}
.panel p {{margin:0; color:var(--muted); font-size:14px}}
.dark {{background:var(--charcoal); color:#E9E6DF; border-radius:6px; padding:20px 22px; margin-bottom:14px}}
.dark .k {{font-size:12px; letter-spacing:.1em; text-transform:uppercase; color:var(--gold)}}
.dark .v {{font-family:var(--serif); font-size:28px; font-weight:600; color:#fff; line-height:1.2; margin-top:2px}}
.dark .d {{font-size:14px; color:#B9C0C6; margin-top:6px; max-width:880px}}
[data-testid="stVerticalBlockBorderWrapper"] {{border-color:var(--rule) !important; border-radius:6px !important; background:var(--paper)}}

/* ── bars (workload) */
.bars .bar {{display:grid; grid-template-columns:200px 1fr 36px; gap:10px; align-items:center; font-size:13.5px; padding:4px 0}}
.bars .track {{background:#E6E1D6; height:8px; border-radius:4px; overflow:hidden}}
.bars .fill {{background:var(--emerald); height:100%; border-radius:4px}}
.bars .n {{text-align:right; color:var(--muted); font-variant-numeric:tabular-nums}}

/* ── metrics ─────────────────────────────────────────────────── */
.metric {{background:var(--paper); border:1px solid var(--rule); border-radius:6px; padding:14px 16px 12px; height:100%}}
.metric .l {{font-size:12.5px; font-weight:600; color:var(--muted); letter-spacing:.02em}}
.metric .v {{font-size:30px; font-weight:600; color:var(--ink); line-height:1.15; margin:4px 0 2px; font-variant-numeric:tabular-nums}}
.metric .v small {{font-size:15px; color:var(--muted); font-weight:500}}
.metric .d {{font-size:12.5px; color:var(--muted); line-height:1.45}}
.metric.ok .v {{color:var(--ok)}} .metric.warn .v {{color:var(--warn)}} .metric.bad .v {{color:var(--bad)}}

/* ── status ──────────────────────────────────────────────────── */
.st {{display:inline-flex; align-items:center; gap:6px; font-size:12px; font-weight:600; padding:2px 9px; border-radius:3px;
  border:1px solid currentColor; white-space:nowrap; background:transparent}}
.st:before {{content:""; width:6px; height:6px; border-radius:50%; background:currentColor}}
.st.ok {{color:var(--ok)}} .st.warn {{color:var(--warn)}} .st.bad {{color:var(--bad)}} .st.info {{color:var(--info)}} .st.neutral {{color:var(--muted)}}
.label {{display:inline-block; font-size:11.5px; font-weight:600; letter-spacing:.04em; padding:1px 7px; border-radius:3px;
  background:#E6E1D6; color:#4a4f55; margin-right:4px}}
.label.gold {{background:#EFE6D2; color:#6d5a2e}}

/* ── lists, rows, timeline ───────────────────────────────────── */
.row {{display:flex; gap:14px; align-items:flex-start; padding:11px 0; border-bottom:1px solid var(--rule)}}
.row:last-child {{border-bottom:0}}
.row .t {{font-size:12.5px; color:var(--muted); min-width:120px; font-variant-numeric:tabular-nums}}
.row .b {{flex:1; font-size:14.5px}} .row .b small {{display:block; color:var(--muted); font-size:13px; margin-top:2px}}
.kv {{display:grid; grid-template-columns:200px 1fr; gap:6px 16px; font-size:14.5px}}
.kv .k {{color:var(--muted)}}
.timeline {{border-left:1px solid var(--rule); margin-left:14px; padding-left:22px}}
.step {{position:relative; background:var(--paper); border:1px solid var(--rule); border-radius:6px; padding:12px 16px; margin-bottom:8px}}
.step .dot {{position:absolute; left:-31px; top:15px; width:16px; height:16px; border-radius:50%; border:3px solid var(--ivory)}}
.step .top {{display:flex; gap:10px; align-items:center; flex-wrap:wrap}}
.step .who {{font-weight:600; font-size:14.5px}} .step .act {{font-size:14.5px; color:var(--ink)}}
.step .meta {{margin-left:auto; display:flex; gap:8px; align-items:center}}
.step .why {{color:var(--muted); font-size:13.5px; margin:5px 0 3px}} .step .res {{font-size:14.5px; font-weight:500}}
.step details {{margin-top:6px}} .step summary {{cursor:pointer; color:var(--emerald); font-size:13px; font-weight:600}}
.step details ul {{padding-left:20px; margin:4px 0}} .step details li {{font-size:13px; margin:2px 0}}
.code {{font-family:ui-monospace,Consolas,monospace; font-size:12px; background:#E9E5DC; color:#3d434a; border-radius:3px; padding:1px 6px}}
.ms {{font-size:12px; color:var(--muted)}}
.outcome {{border:1px solid var(--rule); border-radius:6px; padding:14px 18px; margin:8px 0 12px; background:var(--paper)}}
.outcome .k {{font-size:12px; font-weight:700; letter-spacing:.08em; text-transform:uppercase}}
.outcome .v {{font-size:17px; font-weight:500; margin-top:4px; line-height:1.45}}
.outcome.ok {{border-color:#b9d6c7; background:#f1f6f2}} .outcome.ok .k {{color:var(--ok)}}
.outcome.warn {{border-color:#e6cfa6; background:#faf4ea}} .outcome.warn .k {{color:var(--warn)}}
.outcome.bad {{border-color:#e6c0bb; background:#faf0ee}} .outcome.bad .k {{color:var(--bad)}}
.empty {{border:1px dashed var(--rule); border-radius:6px; padding:22px; text-align:center; color:var(--muted); background:var(--paper)}}
.empty b {{display:block; color:var(--ink); font-size:15px; margin-bottom:4px}}
.note {{font-size:13px; color:var(--muted)}}

/* ── controls ────────────────────────────────────────────────── */
.stButton>button, .stDownloadButton>button, [data-testid="stFormSubmitButton"]>button {{border-radius:4px; font-weight:600; font-size:14px;
  border:1px solid #c9c3b6; background:var(--paper); color:var(--ink); padding:.42rem 1rem; transition:background .12s, border-color .12s}}
.stButton>button:hover, .stDownloadButton>button:hover {{border-color:var(--emerald); color:var(--emerald); background:#fff}}
.stButton>button[kind="primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{background:var(--emerald); border-color:var(--emerald); color:#fff}}
.stButton>button[kind="primary"]:hover {{background:#0f2f2c; color:#fff}}
.stTabs [data-baseweb="tab-list"] {{gap:24px; border-bottom:1px solid var(--rule)}}
.stTabs [data-baseweb="tab"] {{padding:8px 0; height:auto; font-weight:500; color:var(--muted); background:transparent}}
.stTabs [aria-selected="true"] {{color:var(--ink) !important; box-shadow:inset 0 -2px 0 var(--gold-deep)}}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{display:none}}
[data-testid="stDataFrame"] {{border:1px solid var(--rule); border-radius:6px; overflow:hidden}}
[data-testid="stExpander"] {{border:1px solid var(--rule); border-radius:6px; background:var(--paper)}}
[data-baseweb="select"] > div, [data-baseweb="input"] > div, .stTextInput input, .stTextArea textarea {{border-radius:4px !important}}
div[role="dialog"] {{border-radius:8px}}

@media (max-width: 760px) {{
  .page-title {{font-size:30px}} .kv {{grid-template-columns:1fr}} .row {{flex-direction:column; gap:2px}}
  .step .meta {{margin-left:0}} .metric .v {{font-size:24px}}
}}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
