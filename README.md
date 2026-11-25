# acme-weekly-exec-report

A weekly executive KPI report that builds itself: **read the KPI layer, write a multi-sheet Excel workbook, six chart images and an interactive Plotly page, and assemble the email, with a dry-run by default.**

> **All data is synthetic.** It comes from the sibling repos `acme-rewards-data` (generator) and `acme-kpi-layer` (dbt + DuckDB). No real company, customer, partner or programme is described, and every number below is a result on that synthetic dataset (history 2026-04-27 to 2026-11-01). The report's before/after preparation time is `[FILL: your own estimate, labelled as an estimate]`.

## The problem

A leadership report is assembled by hand every week, errors creep in, and nobody is sure which definition sits behind each number.

## Approach

- **Read-only input.** The report opens the KPI layer's DuckDB read-only and reads the `rpt_*` tables (`rpt_executive_weekly`, `rpt_marketing_daily`, `rpt_retention_cohorts`, `rpt_rfm_segments`). It recomputes no metric, so its numbers are the same as every other consumer of the layer. Two reads are outside those four tables, both stored values: `repeat_purchase_rate` (published only in `metric_registry`; no `rpt_*` reshapes it) and the data-quality counts (row counts of the defect flags and quarantine tables).
- **Workbook** (`acme-weekly-report.xlsx`): Executive Summary, then one sheet per KPI that exists (Net Revenue, Active Customers, Avg Order Value, Retention, Repeat Purchase, RFM Segments), Data Quality (the 12 defect checks D01 to D12 with rows affected and treatment) and Definitions (the KPI dictionary: meaning, formula, grain, owner, status). Deferred metrics (churn, lifetime value, programme ROI) have no sheet.
- **Email built for webmail.** Webmail strips scripts, so the six charts are static PNGs embedded by Content-ID (`cid:`), in a table-and-inline-style HTML body with a plain-text alternative. The workbook and the interactive HTML (plotly.js inlined, works offline) are attachments.
- **Dry-run is the default.** `make dry-run` writes the message as `.eml` under `out/` and sends nothing. A real SMTP send needs `--send` **and** `ACME_REPORT_SEND=1` **and** `ACME_SMTP_HOST` in the environment; no make target does it and no credential is stored in the repo.
- **Tests first.** `tests/` was written before the modules (first commit): fixture DuckDB for unit tests, plus integration tests on the real KPI layer.

## Run it

```bash
# 1. build the input: synthetic parquet, then the dbt KPI layer (sibling folders)
make kpi-layer      # make gen in ../acme-rewards-data, make build in ../acme-kpi-layer

# 2. this repo
make setup          # uv sync
make dry-run        # workbook, charts, interactive HTML, email as .eml; sends nothing
make qa             # lint + pytest + dry-run
make scan           # denylist check (the denylist lives outside the repo, local only)
```

`ACME_KPI_DB` overrides the DuckDB path (default `../acme-kpi-layer/data/acme.duckdb`). `make qa` is the command that must pass.

### Real send (opt-in, never run by CI or by the make targets)

```bash
export ACME_REPORT_SEND=1 ACME_SMTP_HOST=smtp.example.test ACME_SMTP_USER=... ACME_SMTP_PASSWORD=...
export ACME_REPORT_TO=you@example.test ACME_REPORT_FROM=reports@example.test
uv run python -m acme_exec_report --send     # STARTTLS on port 587 (ACME_SMTP_PORT to change)
```

Use a throwaway test inbox. Without `ACME_REPORT_SEND=1` the `--send` flag refuses and exits 2.

## `make dry-run` output

```text
$ make dry-run
uv run python -m acme_exec_report
report week: 2026-10-26 to 2026-11-01 (synthetic data)
workbook:    out/week-2026-10-26/acme-weekly-report.xlsx
charts:      6 PNG in out/week-2026-10-26/charts
interactive: out/week-2026-10-26/acme-weekly-report-interactive.html
dry-run: nothing sent. Message written to out/week-2026-10-26/weekly-report.eml
```

The latest complete week (synthetic) in the report:

| KPI | This week | Prior week |
|---|---|---|
| Net revenue | 157,670.77 | 162,023.74 |
| Completed orders | 4,130 | 3,906 |
| Average order value | 38.18 | 41.48 |
| Active customers (30 days, as of week end) | 10,027 | 10,154 |
| Repeat purchase rate (whole history) | 69.6% | |

Data Quality sheet, rows affected per defect check (same counts as the KPI layer's `docs/defect-handling.md`): D01 723, D02 426, D03 271, D04 90, D05 841 (389 ledger + 452 orders), D06 252, D07 12,832 (11,992 events + 840 signups), D08 8,994, D09 1 gap, D10 963 (210 customers + 753 orders), D11 37, D12 50.

## Do the numbers match?

`tests/test_integration.py` runs against the real DuckDB and checks that each weekly net revenue equals the sum of the daily `rpt_marketing_daily` values; that the weekly totals (3,354,575.86 revenue, 84,931 completed orders) plus the documented D04 bridge (2,707.47 and 90 orders) equal `truth.json` (3,357,283.33 and 85,021); and that the 12 defect counts equal the documented ones. Unit tests on the fixture check that workbook cells equal the `rpt_*` values unchanged, that every `cid:` in the email has an image part, and that the email has no script and no remote URL.

## Layout

```text
src/acme_exec_report/  data.py (read rpt_*), xlsx.py, charts.py (6 PNG), plotly_html.py,
                       email_builder.py (CID), send.py (dry-run default), cli.py
tests/                 fixture DuckDB (conftest.py), unit tests, integration tests
docs/CI.md             what CI runs, the two deploy keys to create (not created), how to enable
```

## Stack

Python 3.12 with `uv`, DuckDB, pandas, openpyxl, matplotlib, Plotly, `smtplib`, pytest, ruff, Make.

## Limits

- The dashboard is a Plotly HTML page; a Metabase dashboard is a separate later update, not in this repo yet.
- No type checker or security scanner runs here (`make qa` is lint + tests + dry-run); mypy and bandit are not set up.
- CI's `data-build` job is off until the deploy keys exist (`docs/CI.md`). `static` runs on every push.
- The latest week is the last complete ISO week; the first cohort month (April) is marked not fully observed in the workbook.

## Licence

MIT. The copyright holder is a placeholder until the author fills it in before the repo goes public.
