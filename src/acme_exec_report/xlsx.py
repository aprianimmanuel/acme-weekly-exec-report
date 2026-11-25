"""Multi-sheet workbook: summary, one sheet per existing KPI, data quality, definitions."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .data import ReportData

SHEETS = [
    "Executive Summary",
    "Net Revenue",
    "Active Customers",
    "Avg Order Value",
    "Retention",
    "Repeat Purchase",
    "RFM Segments",
    "Data Quality",
    "Definitions",
]

SYNTHETIC = "All data is synthetic (generated dataset). No real company or customers."
HEADER_ROW = 4  # 1-based row of the table header; title, note, blank above it
_HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
_FMT = {"money": "#,##0.00", "int": "#,##0", "pct": "0.0%", "date": "yyyy-mm-dd"}


def _sheet(writer, name, df: pd.DataFrame, title: str, note: str, formats: dict[str, str]):
    df.to_excel(writer, sheet_name=name, index=False, startrow=HEADER_ROW - 1)
    ws = writer.sheets[name]
    ws["A1"], ws["A1"].font = title, Font(bold=True, size=14)
    ws["A2"], ws["A2"].font = f"{note} {SYNTHETIC}", Font(italic=True, color="555555")
    for c in ws[HEADER_ROW]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), _HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, col in enumerate(df.columns, start=1):
        letter = get_column_letter(i)
        width = max(len(str(col)), *(len(str(v)) for v in df[col].head(200))) + 2
        ws.column_dimensions[letter].width = min(max(width, 12), 70)
        if col in formats:
            for r in range(HEADER_ROW + 1, HEADER_ROW + 1 + len(df)):
                ws.cell(r, i).number_format = _FMT[formats[col]]
    ws.freeze_panes = ws.cell(HEADER_ROW + 1, 1)
    return ws


def _summary_frame(d: ReportData) -> pd.DataFrame:
    labels = [
        ("net_revenue", "Net revenue", "money"),
        ("completed_orders", "Completed orders", "int"),
        ("average_order_value", "Average order value", "money"),
        ("active_customers_30d", "Active customers (30 days)", "int"),
        ("repeat_purchase_rate", "Repeat purchase rate (whole history)", "pct"),
    ]
    rows = []
    for key, label, kind in labels:
        s = d.summary[key]
        change = None
        if s["prior"]:
            change = (s["value"] - s["prior"]) / s["prior"]
        rows.append(
            {
                "KPI": label,
                "This week": s["value"],
                "Prior week": s["prior"],
                "Change vs prior week": change,
                "_kind": kind,
            }
        )
    return pd.DataFrame(rows)


def write_workbook(d: ReportData, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    w = d.weekly
    note = f"Week {d.report_week_start} to {d.report_week_end}."
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        summ = _summary_frame(d)
        kinds = summ.pop("_kind")
        ws = _sheet(
            xw,
            "Executive Summary",
            summ,
            "Executive Summary",
            note,
            {"Change vs prior week": "pct"},
        )
        for i, kind in enumerate(kinds, start=HEADER_ROW + 1):
            for col in (2, 3):
                ws.cell(i, col).number_format = _FMT[kind]
        ws.column_dimensions["A"].width = 38

        _sheet(
            xw,
            "Net Revenue",
            w[
                ["week_start", "week_end", "is_complete_week", "net_revenue", "completed_orders"]
            ].rename(
                columns={
                    "week_start": "Week start",
                    "week_end": "Week end",
                    "is_complete_week": "Complete week",
                    "net_revenue": "Net revenue",
                    "completed_orders": "Completed orders",
                }
            ),
            "Net revenue by ISO week",
            note,
            {
                "Net revenue": "money",
                "Completed orders": "int",
                "Week start": "date",
                "Week end": "date",
            },
        )
        _sheet(
            xw,
            "Active Customers",
            w[["week_start", "week_end", "active_customers_30d"]].rename(
                columns={
                    "week_start": "Week start",
                    "week_end": "Week end",
                    "active_customers_30d": "Active customers (30 days, as of week end)",
                }
            ),
            "Active customers, rolling 30 days",
            note,
            {
                "Active customers (30 days, as of week end)": "int",
                "Week start": "date",
                "Week end": "date",
            },
        )
        _sheet(
            xw,
            "Avg Order Value",
            w[["week_start", "week_end", "average_order_value", "completed_orders"]].rename(
                columns={
                    "week_start": "Week start",
                    "week_end": "Week end",
                    "average_order_value": "Average order value",
                    "completed_orders": "Completed orders (denominator)",
                }
            ),
            "Average order value by ISO week",
            note,
            {
                "Average order value": "money",
                "Completed orders (denominator)": "int",
                "Week start": "date",
                "Week end": "date",
            },
        )
        r = d.retention
        _sheet(
            xw,
            "Retention",
            r.rename(
                columns={
                    "cohort_month": "Signup cohort month",
                    "retention_30d": "30-day retention",
                    "retention_60d": "60-day retention",
                    "retention_90d": "90-day retention",
                    "is_complete_30d": "30d cohort fully observed",
                    "is_complete_60d": "60d cohort fully observed",
                    "is_complete_90d": "90d cohort fully observed",
                }
            ),
            "Retention by signup cohort (30 / 60 / 90 days)",
            "Blank = no member observed long enough yet.",
            {
                "30-day retention": "pct",
                "60-day retention": "pct",
                "90-day retention": "pct",
                "Signup cohort month": "date",
            },
        )
        rc = d.repeat_by_channel.rename(
            columns={
                "signup_channel": "Signup channel",
                "repeat_purchase_rate": "Repeat purchase rate",
            }
        )
        overall = pd.DataFrame(
            [{"Signup channel": "all", "Repeat purchase rate": d.repeat_overall}]
        )
        _sheet(
            xw,
            "Repeat Purchase",
            pd.concat([overall, rc], ignore_index=True),
            "Repeat purchase rate, whole history",
            "Buyers with 2+ completed orders / buyers.",
            {"Repeat purchase rate": "pct"},
        )
        f = d.rfm.rename(
            columns={
                "rfm_segment": "Segment",
                "customers": "Customers",
                "buyers": "All buyers",
                "as_of_date": "As of",
            }
        )
        f["Share of buyers"] = f["Customers"] / f["All buyers"]
        _sheet(
            xw,
            "RFM Segments",
            f,
            "RFM segments, buyers per segment",
            note,
            {"Customers": "int", "All buyers": "int", "Share of buyers": "pct", "As of": "date"},
        )
        q = d.data_quality.rename(
            columns={
                "check_id": "Check",
                "defect": "Defect",
                "rows_affected": "Rows affected",
                "detail": "Detail",
                "treatment": "Treatment",
                "status": "Status",
            }
        )
        _sheet(
            xw,
            "Data Quality",
            q,
            "Data quality: the 12 defect checks",
            "Counts are rows touched in the KPI layer's staging; every one is flagged, "
            "fixed or excluded, none is dropped silently.",
            {"Rows affected": "int"},
        )
        dfn = d.definitions.rename(
            columns={
                "metric_name": "Metric",
                "business_meaning": "Meaning",
                "formula": "Formula",
                "grain": "Grain",
                "owner": "Owner",
                "status": "Status",
                "metric_id": "Key",
            }
        )
        dfn = dfn[["Metric", "Meaning", "Formula", "Grain", "Owner", "Status", "Key"]]
        ws = _sheet(
            xw,
            "Definitions",
            dfn,
            "Metric definitions (KPI dictionary)",
            "Copied from the KPI layer's seed; deferred metrics are listed, not reported.",
            {},
        )
        for row in ws.iter_rows(min_row=HEADER_ROW + 1):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions["B"].width = 50
        ws.column_dimensions["C"].width = 90
    return path
