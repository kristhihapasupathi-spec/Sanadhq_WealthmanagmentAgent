# dashboard/

Two copies of the same page, for two different jobs.

| File | What it is |
|---|---|
| `standalone.html` | **Double-click this one.** A self-contained page: the data is baked in, d3 and the fonts come from a CDN. No account, no server, nothing to install. 160 KB. |
| `index.html` | The same page code as it lives in the hosted dashboard. It is a *fragment* — no doctype, and it expects the host to provide `d3`, the `dash` data API and the theme tokens. Opening it directly gives a blank page. |
| `data/*.csv` | The six datasets, exported from `data/evidence/sanad.db`. |
| `export_data.py` | Regenerates `data/*.csv` from the evidence store. |
| `build_standalone.py` | Rebuilds `standalone.html` from `index.html` + `data/*.csv`. |

The hosted copy is at https://claude.ai/artifact/SUf227jq7ayUZo3rnVgPvn — private
until shared from the page's own Share menu.

## After a new agent run

```bash
.venv/Scripts/python.exe -m sanad ingest            # evidence -> sanad.db
.venv/Scripts/python.exe dashboard/export_data.py # sanad.db  -> data/*.csv
.venv/Scripts/python.exe dashboard/build_standalone.py
```

The hosted copy does not update by itself: its data files have to be uploaded
to the artifact again.

## Editing the page

Change `index.html` — it is the source for both. `build_standalone.py` wraps it
without editing it, so the two cannot drift. The CSS tokens
(`--color-*`, `--cds-*`) are supplied by the host in the hosted copy and by
`build_standalone.py` in the standalone one; a token used in `index.html` must
exist in both.

## A note on the data

`data/facts.csv` carries short verbatim quotes from the issuers' published
filings, each with the document and page it came from. That is quotation with
attribution, which is why these files are tracked while `data/filings/` (the
PDFs themselves) is gitignored. See `../LEGAL.md`.
