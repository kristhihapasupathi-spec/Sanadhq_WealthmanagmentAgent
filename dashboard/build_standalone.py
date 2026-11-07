"""Build a standalone copy of the dashboard that opens from a double-click.

`index.html` is written for the hosted dashboard: it is a fragment with no
doctype, and it expects the host to have already defined `d3`, a `dash` data
API and a set of theme tokens. Opening it directly gives a blank page.

This script wraps that same page code in everything the host would otherwise
supply -- the tokens, a `dash` shim over the CSVs in `data/`, and d3 from a
CDN -- and writes `standalone.html`. The page code itself is not edited, so
the two stay in step: change `index.html` and run this again.

    python dashboard/build_standalone.py

The result needs an internet connection for d3 and the fonts, and nothing
else. No account, no server.
"""

import csv
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

# dataset id -> csv file. The ids are the ones the page's data-source
# attributes name, so they must match what the hosted datasets are called.
DATASETS = {
    "run": "run.csv",
    "documents": "documents.csv",
    "leverage": "leverage.csv",
    "inputs": "inputs.csv",
    "budget": "budget.csv",
    "facts": "facts.csv",
}

SHELL_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SANAD agent run</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400&family=Inter:wght@400;500&display=swap">
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<style>
  /* The tokens the hosted dashboard would provide. Light values on :root,
     redefined for dark so the page follows the reader's system setting. */
  :root {
    --color-bg: #fbfaf9;
    --color-panel: #ffffff;
    --color-fg: #1c1a17;
    --color-fg-muted: #6b665f;
    --color-border-line: #e3dfd9;
    --color-ok: #1f7a4d;
    --color-warn: #8a5a12;
    --color-bad: #a32b22;
    --cds-chart-muted: #c9c3ba;
    --cds-chart-grid: #ece8e2;
    --cds-chart-axis: #cfc9c1;
    --cds-chart-reference: #8f8880;
    --cds-surface-popover: #ffffff;
    --cds-border: #ddd8d1;
    --cds-shadow-popover: 0 6px 20px rgba(28, 26, 23, .12);
    --cds-text-secondary: #6b665f;
    --cds-radius: 8px;
    --cds-pad-xs: 4px; --cds-pad-sm: 8px; --cds-pad-md: 12px;
    --cds-pad-lg: 16px; --cds-pad-xl: 24px;
    --cds-gap-xs: 4px; --cds-gap-sm: 8px; --cds-gap-md: 12px;
    --cds-gap-lg: 20px; --cds-gap-xl: 32px;
    --cds-font-size-caption: 12px;
    --cds-font-size-body: 14px;
    --cds-font-size-heading: 17px;
    --cds-font-size-title: 26px;
    --cds-font-weight-medium: 500;
    --cds-dur-slow: .3s;
    --cds-dur-fast: .12s;
    --font-anthropic-sans: Inter, -apple-system, "Segoe UI", system-ui, sans-serif;
    --font-anthropic-serif: "Source Serif 4", Georgia, "Times New Roman", serif;
    color-scheme: light;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --color-bg: #15130f;
      --color-panel: #1e1b17;
      --color-fg: #f2ece3;
      --color-fg-muted: #a39b90;
      --color-border-line: #342f28;
      --color-ok: #5fcf96;
      --color-warn: #d9a654;
      --color-bad: #e8766b;
      --cds-chart-muted: #4a443b;
      --cds-chart-grid: #2a2520;
      --cds-chart-axis: #4a443b;
      --cds-chart-reference: #7e766a;
      --cds-surface-popover: #262118;
      --cds-border: #3a342c;
      --cds-shadow-popover: 0 6px 20px rgba(0, 0, 0, .5);
      --cds-text-secondary: #a39b90;
      color-scheme: dark;
    }
  }
  :root[data-theme="dark"] {
    --color-bg: #15130f;
    --color-panel: #1e1b17;
    --color-fg: #f2ece3;
    --color-fg-muted: #a39b90;
    --color-border-line: #342f28;
    --color-ok: #5fcf96;
    --color-warn: #d9a654;
    --color-bad: #e8766b;
    --cds-chart-muted: #4a443b;
    --cds-chart-grid: #2a2520;
    --cds-chart-axis: #4a443b;
    --cds-chart-reference: #7e766a;
    --cds-surface-popover: #262118;
    --cds-border: #3a342c;
    --cds-shadow-popover: 0 6px 20px rgba(0, 0, 0, .5);
    --cds-text-secondary: #a39b90;
    color-scheme: dark;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--color-bg);
    color: var(--color-fg);
    font-family: var(--font-anthropic-sans);
    font-size: var(--cds-font-size-body);
  }
  #dash-root {
    max-width: 1100px;
    margin-inline: auto;
    padding-block: var(--cds-pad-xl);
    padding-left: max(16px, env(safe-area-inset-left, 0px));
    padding-right: max(16px, env(safe-area-inset-right, 0px));
  }
  img { max-width: 100%; }
  [hidden] { display: none !important; }
  .dash-skeleton {
    display: inline-block;
    min-width: 3.5rem;
    border-radius: 4px;
    background: var(--cds-chart-grid);
    color: transparent !important;
  }
  .standalone-note {
    max-width: 1100px;
    margin: 0 auto;
    padding: var(--cds-pad-sm) max(16px, env(safe-area-inset-left, 0px));
    font-size: var(--cds-font-size-caption);
    color: var(--color-fg-muted);
    border-bottom: 1px solid var(--color-border-line);
  }
  table { min-width: 0; }
</style>
</head>
<body>
<p class="standalone-note">Offline copy, built from the evidence store on
__BUILT__. The hosted version is the same page.</p>
<div id="dash-root">
"""

SHELL_TAIL = """
</div>
</body>
</html>
"""

SHIM = """
<script>
  // Stands in for the dashboard host: the same small surface the page uses,
  // over data baked into this file instead of fetched per reader.
  (function () {
    const RAW = __DATA__;
    const made = {};
    Object.entries(RAW).forEach(([id, d]) => {
      made[id] = {status: 'ok', data: d.rows, columns: d.columns,
                  message: '', refreshing: false, meta: []};
    });

    const draws = [];
    const run = () => draws.forEach(({name, fn}) => {
      document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
        try { fn(el); } catch (e) { console.error(name, e); }
      });
    });

    window.dash = {
      data: (id) => made[id] || {status: 'missing', data: [], columns: [],
                                 message: 'no such dataset', refreshing: false,
                                 meta: []},
      draw: (name, fn) => {
        if (typeof fn === 'function') { draws.push({name, fn}); return; }
        draws.filter((d) => d.name === name).forEach(({fn: f}) => {
          document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
            try { f(el); } catch (e) { console.error(name, e); }
          });
        });
      },
      onData: (fn) => { fn(); },
      calc: () => {},
      loader: () => {},
      refresh: () => {},
      params: () => ({}),
      setParams: () => {},
      resetParams: () => {},
      setLink: () => {},
      colors: ['#c9643c', '#4a7ba7', '#7a9a52', '#a3763c',
               '#8a6a9c', '#4f9a8f', '#b05a72', '#6b7280'],
    };

    let ready = false;
    const start = () => {
      if (ready) return;
      ready = true;
      run();
    };
    window.addEventListener('load', start);
    document.addEventListener('DOMContentLoaded', start);
    let last = window.innerWidth;
    window.addEventListener('resize', () => {
      if (Math.abs(window.innerWidth - last) < 24) return;
      last = window.innerWidth;
      run();
    });
  })();
</script>
"""


def read_csv(path):
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = [dict(r) for r in reader]
        columns = list(reader.fieldnames or [])
    return {"rows": rows, "columns": columns}


def main():
    page = io.open(HERE / "index.html", encoding="utf-8").read()
    # The host strips this meta itself; it means nothing in a plain browser.
    page = page.replace('<meta name="dash-one-writer">', "")

    data = {}
    for dataset_id, filename in DATASETS.items():
        path = DATA / filename
        if not path.exists():
            raise SystemExit(f"missing {path}. Run dashboard/export_data.py first.")
        data[dataset_id] = read_csv(path)
        print(f"  {dataset_id:11} {len(data[dataset_id]['rows']):5} rows")

    from datetime import date

    head = SHELL_HEAD.replace("__BUILT__", date.today().isoformat())
    shim = SHIM.replace("__DATA__", json.dumps(data, ensure_ascii=False))

    out = HERE / "standalone.html"
    io.open(out, "w", encoding="utf-8").write(head + shim + page + SHELL_TAIL)
    size = out.stat().st_size
    print(f"\nwrote {out} ({size / 1024:.0f} KB)")
    print("open it by double-clicking; it needs internet only for d3 and the fonts.")


if __name__ == "__main__":
    main()
