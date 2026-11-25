"""Read the acme-kpi-layer DuckDB (read-only) into one ReportData object.

No metric logic lives here. Every KPI number is a value of an rpt_* table. Two things are
outside the four rpt_* tables, and are read as stored:
  * repeat_purchase_rate: published only in metric_registry (no rpt_* reshapes it);
  * the data-quality counts: row counts of the defect flags and quarantine tables.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd


class DataError(RuntimeError):
    pass


@dataclass(frozen=True)
class ReportData:
    weekly: pd.DataFrame
    daily: pd.DataFrame
    retention: pd.DataFrame
    rfm: pd.DataFrame
    repeat_overall: float
    repeat_by_channel: pd.DataFrame
    data_quality: pd.DataFrame
    definitions: pd.DataFrame
    report_week_start: dt.date
    report_week_end: dt.date
    as_of_date: dt.date
    summary: dict


# (check_id, defect, treatment, [(label, sql returning one count)], status when rows > 0)
_DQ_SPECS = [
    (
        "D01",
        "Duplicate order rows",
        "Re-sent rows dropped (quarantined); first row kept",
        [("rows", "select count(*) from quarantine_orders")],
        "Handled: quarantined",
    ),
    (
        "D02",
        "Order items with no order",
        "Lines kept out of staging (quarantined)",
        [("lines", "select count(*) from quarantine_order_items")],
        "Handled: quarantined",
    ),
    (
        "D03",
        "Guest orders (no customer)",
        "Kept in revenue; excluded from customer KPIs",
        [("orders", "select count(*) from stg_orders where is_guest_order")],
        "Handled: flagged",
    ),
    (
        "D04",
        "Completed orders with zero or negative amount",
        "Flagged; excluded from the order KPI base",
        [("orders", "select count(*) from stg_orders where is_nonpositive_completed_amount")],
        "Handled: excluded",
    ),
    (
        "D05",
        "Points earned without an order, and orders without an earn entry",
        "Flagged on both sides, reported",
        [
            (
                "ledger entries",
                "select count(*) from stg_points_ledger where is_earn_without_order",
            ),
            ("orders", "select count(*) from stg_orders where is_missing_earn_entry"),
        ],
        "Handled: flagged",
    ),
    (
        "D06",
        "Duplicate customer accounts",
        "Mapped to one canonical customer in KPI base",
        [("accounts", "select count(*) from stg_customers where is_duplicate_account")],
        "Handled: merged",
    ),
    (
        "D07",
        "Mixed timestamp formats, local time without offset",
        "All formats parsed; local offset removed",
        [
            ("events", "select count(*) from stg_events where is_ts_shift_corrected"),
            ("signups", "select count(*) from stg_customers where is_signup_ts_shift_corrected"),
        ],
        "Handled: corrected",
    ),
    (
        "D08",
        "Late-arriving events",
        "Flagged with an estimated lag",
        [("events", "select count(*) from stg_events where is_late_arrival")],
        "Handled: flagged",
    ),
    (
        "D09",
        "Gap where one device sent nothing",
        "Reported; there are no rows to repair",
        [("gap(s)", "select count(*) from gap_report")],
        "Reported",
    ),
    (
        "D10",
        "Test accounts with orders",
        "Excluded from every KPI base",
        [
            ("customers", "select count(*) from stg_customers where is_test"),
            (
                "orders",
                "select count(*) from kpi_base_orders_excluded "
                "where reason_code = 'D10_TEST_ACCOUNT'",
            ),
        ],
        "Handled: excluded",
    ),
    (
        "D11",
        "Redemptions larger than the balance",
        "Flagged",
        [("redemptions", "select count(*) from stg_redemptions where exceeds_balance")],
        "Handled: flagged",
    ),
    (
        "D12",
        "Amounts exported as text with thousands separators",
        "Parsed strictly to numbers",
        [("orders", "select count(*) from stg_orders where had_thousands_separator")],
        "Handled: corrected",
    ),
]


def _scalar(con, sql: str):
    return con.execute(sql).fetchone()[0]


def _data_quality(con) -> pd.DataFrame:
    rows = []
    for check_id, defect, treatment, parts, status in _DQ_SPECS:
        counts = [(label, int(_scalar(con, sql))) for label, sql in parts]
        total = sum(c for _, c in counts)
        detail = "; ".join(f"{c:,} {label}" for label, c in counts)
        rows.append(
            {
                "check_id": check_id,
                "defect": defect,
                "rows_affected": total,
                "detail": detail,
                "treatment": treatment,
                "status": status if total else "None found",
            }
        )
    return pd.DataFrame(rows)


def _as_date(v) -> dt.date:
    return pd.Timestamp(v).date()


def _num(v):
    return None if v is None or pd.isna(v) else float(v)


def _summary(weekly: pd.DataFrame, report_start, repeat_overall: float) -> dict:
    idx = weekly.index[weekly["week_start"] == report_start][0]
    cur = weekly.loc[idx]
    prev = weekly.loc[idx - 1] if idx > 0 else None
    out = {}
    for col in ("net_revenue", "completed_orders", "average_order_value", "active_customers_30d"):
        out[col] = {
            "value": _num(cur[col]),
            "prior": _num(prev[col]) if prev is not None else None,
        }
    out["repeat_purchase_rate"] = {"value": repeat_overall, "prior": None}
    return out


def load_report_data(db_path: str | Path) -> ReportData:
    db_path = Path(db_path)
    if not db_path.exists():
        raise DataError(
            f"DuckDB not found: {db_path}. Build the KPI layer first: make kpi-layer "
            "(or set ACME_KPI_DB)."
        )
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        weekly = con.execute("select * from rpt_executive_weekly order by week_start").df()
        daily = con.execute("select * from rpt_marketing_daily order by report_date").df()
        retention = con.execute("select * from rpt_retention_cohorts order by cohort_month").df()
        rfm = con.execute("select * from rpt_rfm_segments order by customers desc").df()
        reg = """select dimension_value, value from metric_registry
                 where metric_id = 'repeat_purchase_rate' and grain = 'all_time'"""
        repeat = con.execute(reg + " and dimension = 'all'").fetchone()
        channels = con.execute(
            reg.replace(
                "dimension_value, value",
                "dimension_value as signup_channel, value as repeat_purchase_rate",
            )
            + " and dimension = 'signup_channel' order by 1"
        ).df()
        definitions = con.execute("select * from kpi_dictionary").df()
        dq = _data_quality(con)
    except duckdb.Error as exc:
        raise DataError(f"KPI layer tables missing or unreadable in {db_path}: {exc}") from exc
    finally:
        con.close()
    if repeat is None:
        raise DataError("repeat_purchase_rate not found in metric_registry")
    complete = weekly[weekly["is_complete_week"]]
    if complete.empty:
        raise DataError("no complete week in rpt_executive_weekly")
    last = complete.iloc[-1]
    repeat_overall = float(repeat[1])
    return ReportData(
        weekly=weekly,
        daily=daily,
        retention=retention,
        rfm=rfm,
        repeat_overall=repeat_overall,
        repeat_by_channel=channels,
        data_quality=dq,
        definitions=definitions,
        report_week_start=_as_date(last["week_start"]),
        report_week_end=_as_date(last["week_end"]),
        as_of_date=_as_date(rfm["as_of_date"].iloc[0] if len(rfm) else last["week_end"]),
        summary=_summary(weekly, last["week_start"], repeat_overall),
    )
