"""python -m acme_exec_report: build every artifact, then dry-run (default) or send."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .charts import render_charts
from .config import default_db_path, default_out_dir
from .data import DataError, load_report_data
from .email_builder import build_message
from .plotly_html import write_interactive_html
from .send import SendError, deliver
from .xlsx import write_workbook


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(Path.cwd()))
    except ValueError:
        return str(p)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="acme_exec_report", description=__doc__)
    ap.add_argument(
        "--db", type=Path, default=Path(os.environ.get("ACME_KPI_DB", default_db_path()))
    )
    ap.add_argument("--out", type=Path, default=default_out_dir())
    ap.add_argument("--to", default=os.environ.get("ACME_REPORT_TO", "executives@example.invalid"))
    ap.add_argument(
        "--sender", default=os.environ.get("ACME_REPORT_FROM", "reports@example.invalid")
    )
    ap.add_argument(
        "--send",
        action="store_true",
        help="really send via SMTP (also needs ACME_REPORT_SEND=1); default is dry-run",
    )
    args = ap.parse_args(argv)

    if args.send and os.environ.get("ACME_REPORT_SEND") != "1":
        print(
            "refusing to send: set ACME_REPORT_SEND=1 to opt in (default is dry-run)",
            file=sys.stderr,
        )
        return 2
    try:
        d = load_report_data(args.db)
        week = args.out / f"week-{d.report_week_start}"
        pngs = render_charts(d, week / "charts")
        xlsx = write_workbook(d, week / "acme-weekly-report.xlsx")
        html = write_interactive_html(d, week / "acme-weekly-report-interactive.html")
        msg = build_message(
            d, pngs, xlsx, html, sender=args.sender, to=[t.strip() for t in args.to.split(",")]
        )
        eml = deliver(msg, out_dir=week, dry_run=not args.send)
    except (DataError, SendError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"report week: {d.report_week_start} to {d.report_week_end} (synthetic data)")
    print(f"workbook:    {_rel(xlsx)}")
    print(f"charts:      {len(pngs)} PNG in {_rel(week / 'charts')}")
    print(f"interactive: {_rel(html)}")
    if eml:
        print(f"dry-run: nothing sent. Message written to {_rel(eml)}")
    else:
        print(f"sent to {msg['To']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
