"""HTML email: charts embedded by Content-ID (webmail strips scripts and blocks remote images),
the workbook and the interactive HTML attached. Inline styles and tables only."""

from __future__ import annotations

from email.message import EmailMessage
from email.utils import make_msgid
from html import escape
from pathlib import Path

from .charts import CHART_NAMES, CHART_TITLES
from .data import ReportData

XLSX_NAME = "acme-weekly-report.xlsx"
HTML_NAME = "acme-weekly-report-interactive.html"


def _fmt(v, kind: str) -> str:
    if v is None:
        return "n/a"
    return {"money": f"{v:,.2f}", "int": f"{v:,.0f}", "pct": f"{v:.1%}"}[kind]


def _tiles(d: ReportData) -> str:
    spec = [
        ("net_revenue", "Net revenue", "money"),
        ("completed_orders", "Completed orders", "int"),
        ("average_order_value", "Average order value", "money"),
        ("active_customers_30d", "Active customers (30d)", "int"),
        ("repeat_purchase_rate", "Repeat purchase rate", "pct"),
    ]
    cells = []
    for key, label, kind in spec:
        s = d.summary[key]
        delta = ""
        if s["prior"]:
            ch = (s["value"] - s["prior"]) / s["prior"]
            color = "#2A7F62" if ch >= 0 else "#B3402A"
            delta = f'<div style="font-size:12px;color:{color}">{ch:+.1%} vs prior week</div>'
        cells.append(
            '<td style="padding:10px 12px;border:1px solid #E5E7EB;vertical-align:top">'
            f'<div style="font-size:12px;color:#6B7280">{escape(label)}</div>'
            f'<div style="font-size:20px;font-weight:bold;color:#1F3A5F">'
            f"{_fmt(s['value'], kind)}</div>{delta}</td>"
        )
    return (
        '<table role="presentation" cellspacing="0" cellpadding="0" '
        'style="border-collapse:collapse;margin:12px 0"><tr>' + "".join(cells) + "</tr></table>"
    )


def _dq_line(d: ReportData) -> str:
    n = len(d.data_quality)
    found = int((d.data_quality["rows_affected"] > 0).sum())
    return (
        f"Data quality: {n} defect checks, {found} found rows; each was flagged, corrected or "
        "excluded before the numbers above. Details are on the Data Quality sheet."
    )


def build_message(
    d: ReportData,
    pngs: list[Path],
    xlsx: Path,
    interactive: Path,
    *,
    sender: str,
    to: list[str],
) -> EmailMessage:
    period = f"{d.report_week_start} to {d.report_week_end}"
    cids = {p.stem: make_msgid(domain="report.invalid") for p in pngs}
    imgs = "".join(
        f'<p style="margin:14px 0"><img src="cid:{cids[n][1:-1]}" alt="{escape(CHART_TITLES[n])}" '
        'width="640" style="max-width:100%;height:auto;border:0"></p>'
        for n in CHART_NAMES
    )
    html = f"""<!doctype html>
<html><body style="font-family:Arial,Helvetica,sans-serif;color:#1F2937;
max-width:680px;margin:0 auto">
<h2 style="color:#1F3A5F;margin-bottom:4px">Weekly executive KPI report</h2>
<div style="color:#6B7280;font-size:13px">Week {period}. All data is synthetic.</div>
{_tiles(d)}
{imgs}
<p style="font-size:13px">{escape(_dq_line(d))}</p>
<p style="font-size:13px">Attached: the Excel workbook (summary, one sheet per KPI, data quality,
definitions) and an interactive HTML dashboard to open in a browser (works offline).</p>
</body></html>"""
    text = (
        f"Weekly executive KPI report, week {period} (synthetic data)\n\n"
        + "\n".join(
            f"- {label}: {_fmt(d.summary[k]['value'], kind)}"
            for k, label, kind in [
                ("net_revenue", "Net revenue", "money"),
                ("completed_orders", "Completed orders", "int"),
                ("average_order_value", "Average order value", "money"),
                ("active_customers_30d", "Active customers (30d)", "int"),
                ("repeat_purchase_rate", "Repeat purchase rate", "pct"),
            ]
        )
        + f"\n\n{_dq_line(d)}\nWorkbook and interactive dashboard attached.\n"
    )
    msg = EmailMessage()
    msg["Subject"] = f"Weekly executive KPI report, {period} (synthetic data)"
    msg["From"] = sender
    msg["To"] = ", ".join(to)
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    html_part = msg.get_body(preferencelist=("html",))
    for p in pngs:
        html_part.add_related(
            p.read_bytes(),
            maintype="image",
            subtype="png",
            cid=cids[p.stem],
            filename=p.name,
            disposition="inline",
        )
    msg.add_attachment(
        xlsx.read_bytes(),
        maintype="application",
        subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=XLSX_NAME,
    )
    msg.add_attachment(
        interactive.read_bytes(), maintype="text", subtype="html", filename=HTML_NAME
    )
    return msg
