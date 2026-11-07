"""Write the real run output as CSVs for the dashboard to attach."""
import csv
import os
import sys
from collections import Counter

sys.path.insert(0, r"C:\Users\Kristhiha Pasupathi\fin-platform")
os.chdir(r"C:\Users\Kristhiha Pasupathi\fin-platform")

from sanad.agents.analyst import Analyst
from sanad.agents.budget import Budget
from sanad.agents.store import SqliteEvidenceStore

OUT = ("C:/Users/KRISTH~1/AppData/Local/Temp/claude/"
       "C--Users-Kristhiha-Pasupathi/69bdebcc-d6b3-4ad0-8c22-aa849a642956/"
       "scratchpad/csv/")
os.makedirs(OUT, exist_ok=True)

store = SqliteEvidenceStore("data/evidence/sanad.db")
facts = list(store.all())

COMPANY = {"aldar": "Aldar Properties", "dib": "Dubai Islamic Bank",
           "enbd": "Emirates NBD"}
AUTHORITY = {
    "aldar-annual-report-2023-full.pdf": "Audited annual report",
    "dib-annual-report-2025.pdf": "Audited annual report",
    "aldar-fy2025-results-presentation.pdf": "Management presentation",
    "dib-q2-2025-earnings-presentation.pdf": "Management presentation",
    "enbd-fy2025-investor-presentation.pdf": "Management presentation",
    "aldar-q4fy25-press-release.pdf": "Press release",
    "aldar-fy2025-earnings-call.pdf": "Earnings call transcript",
}


def write(name, header, rows):
    with open(OUT + name, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name:18} {len(rows):5} rows")


# --- documents read ------------------------------------------------------
by_doc = Counter(f.doc for f in facts)
pages_by_doc = {}
for f in facts:
    pages_by_doc.setdefault(f.doc, set()).add(f.page)
write("documents.csv",
      ["document", "company", "authority", "facts", "pages_read"],
      sorted(
          [[d, COMPANY.get(d.split("-")[0], d.split("-")[0]),
            AUTHORITY.get(d, "Unknown"), n, len(pages_by_doc[d])]
           for d, n in by_doc.items()],
          key=lambda r: -r[3]))

# --- the leverage finding ------------------------------------------------
a = Analyst(store, subject="aldar")
spread = a.leverage_across_bases(debt_period="AT-2025-12-31",
                                 ebitda_period="FY2025",
                                 reported_key="net_debt_to_adj_ebitda")
ORDER = ["as_debt", "equity_credit_50", "excluded"]
WHO = {"as_debt": "A creditor", "equity_credit_50": "A rating agency",
       "excluded": "Aldar's own maturity figure"}
nd = a.net_debt_across_bases(period="AT-2025-12-31")
write("leverage.csv",
      ["basis", "who_reads_it_this_way", "net_debt_to_ebitda", "net_debt_aed"],
      [[spread[k].label, WHO[k], str(spread[k].value), str(nd[k].value)]
       for k in ORDER])

# --- the cited inputs behind that finding --------------------------------
write("inputs.csv",
      ["figure", "value", "unit", "document", "page", "quoted_from_the_page"],
      [[c.key, str(c.value), c.unit, c.doc, c.page,
        " ".join(c.quote.split())]
       for c in spread["as_debt"].inputs])

# --- the page budget ledger ---------------------------------------------
ledger = Budget(limit=100).ledger()
running = 0
rows = []
for c in ledger:
    running += c.pages
    doc = c.note.rsplit(" page ", 1)[0] if " page " in c.note else c.note
    page = c.note.rsplit(" page ", 1)[1] if " page " in c.note else ""
    rows.append([c.at, doc, page, c.pages, running, 100 - running])
write("budget.csv",
      ["read_at", "document", "page", "pages_charged", "running_total",
       "budget_left"], rows)

# --- every debt-relevant fact, for a browsable table --------------------
keep = ("debt", "sukuk", "hybrid", "cash", "ebitda", "tier", "cet1",
        "maturity", "undrawn", "capital_adequacy", "perpetual", "covenant",
        "liquidity")
picked = [f for f in facts if any(t in f.key for t in keep)]
picked.sort(key=lambda f: (f.subject, f.key, f.period))
write("facts.csv",
      ["company", "figure", "value", "unit", "period", "document", "page",
       "quoted_from_the_page", "caveat_the_agent_kept"],
      [[COMPANY.get(f.subject, f.subject), f.key, str(f.value), f.unit,
        f.period, f.doc, f.page, " ".join(f.quote.split())[:200],
        " ".join(f.note.split())[:200]]
       for f in picked])

print()
print("total facts in store:", len(facts))
print("conflicts:", len(store.conflicts()))
print("written to", OUT)
