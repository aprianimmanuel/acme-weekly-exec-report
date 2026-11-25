"""One interactive Plotly page with the same KPIs. Self-contained: plotly.js is inlined."""

from __future__ import annotations

from pathlib import Path

from plotly.io import to_html
from plotly.subplots import make_subplots

from .data import ReportData

BLUE, ORANGE, TEAL = "#1F3A5F", "#D1603D", "#2A9D8F"


def write_interactive_html(d: ReportData, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    w, daily, r = d.weekly, d.daily, d.retention
    fig = make_subplots(
        rows=3,
        cols=2,
        vertical_spacing=0.12,
        subplot_titles=(
            "Net revenue by week",
            "Average order value by week",
            "Active customers, rolling 30 days",
            "Retention by signup cohort",
            "Repeat purchase rate by channel",
            "Buyers per RFM segment",
        ),
    )
    fig.add_bar(
        x=w["week_start"], y=w["net_revenue"], marker_color=BLUE, name="Net revenue", row=1, col=1
    )
    fig.add_scatter(
        x=w["week_start"],
        y=w["average_order_value"],
        mode="lines+markers",
        marker_color=ORANGE,
        name="Average order value",
        row=1,
        col=2,
    )
    a = daily.dropna(subset=["active_customers_30d"])
    fig.add_scatter(
        x=a["report_date"],
        y=a["active_customers_30d"],
        mode="lines",
        marker_color=TEAL,
        name="Active customers (30d)",
        row=2,
        col=1,
    )
    for col, color, name in [
        ("retention_30d", BLUE, "Days 0-30"),
        ("retention_60d", ORANGE, "Days 31-60"),
        ("retention_90d", TEAL, "Days 61-90"),
    ]:
        fig.add_bar(x=r["cohort_month"], y=r[col], marker_color=color, name=name, row=2, col=2)
    c = d.repeat_by_channel
    fig.add_bar(
        x=c["signup_channel"],
        y=c["repeat_purchase_rate"],
        marker_color=BLUE,
        name="Repeat purchase rate",
        row=3,
        col=1,
    )
    f = d.rfm.sort_values("customers")
    fig.add_bar(
        x=f["customers"],
        y=f["rfm_segment"],
        orientation="h",
        marker_color=BLUE,
        name="Customers",
        row=3,
        col=2,
    )
    fig.update_yaxes(tickformat=".0%", row=2, col=2)
    fig.update_yaxes(tickformat=".0%", range=[0, 1], row=3, col=1)
    fig.update_layout(
        height=1000, template="plotly_white", barmode="group", margin=dict(t=60, l=60, r=30, b=40)
    )
    body = to_html(fig, include_plotlyjs=True, full_html=False, div_id="acme-kpi-dashboard")
    title = f"Weekly executive KPI report, week {d.report_week_start} to {d.report_week_end}"
    path.write_text(
        f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>body{{font-family:Arial,Helvetica,sans-serif;margin:24px;color:#1F2937}}
h1{{font-size:20px;color:#1F3A5F}} .note{{color:#6B7280;font-size:13px}}</style></head>
<body><h1>{title}</h1>
<p class="note">All data is synthetic. Hover for values, click legend items to hide a series.
Definitions are in the workbook (Definitions sheet).</p>
{body}
</body></html>""",
        encoding="utf-8",
    )
    return path
