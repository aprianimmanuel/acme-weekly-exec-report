"""Shared fixtures: a tiny DuckDB shaped like the acme-kpi-layer outputs this report reads."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import duckdb
import pytest

WEEK0 = dt.date(2026, 4, 27)  # a Monday
N_WEEKS = 8
FIXTURE_REVENUE = [1000.0 + 100 * i for i in range(N_WEEKS)]
FIXTURE_ORDERS = [25.0 + i for i in range(N_WEEKS)]
# the last week is deliberately incomplete: the report must skip it
FIXTURE_DQ = {
    "D01": 7,
    "D02": 4,
    "D03": 3,
    "D04": 2,
    "D05_ledger": 5,
    "D05_orders": 6,
    "D06": 2,
    "D07_events": 9,
    "D07_customers": 3,
    "D08": 8,
    "D09": 1,
    "D10_customers": 2,
    "D10_orders": 5,
    "D11": 4,
    "D12": 1,
}


def build_fixture(path: Path) -> None:
    con = duckdb.connect(str(path))
    con.execute(
        """create table rpt_executive_weekly (week_start date, week_end date,
        is_complete_week boolean, net_revenue double, completed_orders double,
        average_order_value double, active_customers_30d double)"""
    )
    for i in range(N_WEEKS):
        start = WEEK0 + dt.timedelta(days=7 * i)
        act = None if i < 2 else 500.0 + 10 * i
        con.execute(
            "insert into rpt_executive_weekly values (?,?,?,?,?,?,?)",
            [
                start,
                start + dt.timedelta(days=6),
                i < N_WEEKS - 1,
                FIXTURE_REVENUE[i],
                FIXTURE_ORDERS[i],
                FIXTURE_REVENUE[i] / FIXTURE_ORDERS[i],
                act,
            ],
        )
    con.execute(
        """create table rpt_marketing_daily (report_date date, net_revenue double,
        completed_orders double, average_order_value double, active_customers_30d double)"""
    )
    for d in range(7 * N_WEEKS):
        day = WEEK0 + dt.timedelta(days=d)
        con.execute(
            "insert into rpt_marketing_daily values (?,?,?,?,?)",
            [day, 100.0, 5.0, 20.0, None if d < 29 else 400.0 + d],
        )
    con.execute(
        """create table rpt_retention_cohorts (cohort_month date, retention_30d double,
        retention_60d double, retention_90d double, is_complete_30d boolean,
        is_complete_60d boolean, is_complete_90d boolean)"""
    )
    con.execute(
        """insert into rpt_retention_cohorts values
        ('2026-05-01', 0.40, 0.22, 0.20, true, true, true),
        ('2026-06-01', 0.35, 0.20, null, true, true, false),
        ('2026-07-01', 0.33, null, null, true, false, null)"""
    )
    con.execute(
        """create table rpt_rfm_segments (rfm_segment varchar, customers double,
        buyers double, as_of_date date)"""
    )
    con.execute(
        """insert into rpt_rfm_segments values
        ('champions', 60, 100, '2026-06-21'), ('loyal', 25, 100, '2026-06-21'),
        ('hibernating', 15, 100, '2026-06-21')"""
    )
    con.execute(
        """create table metric_registry (registry_key varchar, metric_id varchar, grain varchar,
        period_start date, period_end date, dimension varchar, dimension_value varchar,
        value double, is_complete_period boolean)"""
    )
    con.execute(
        """insert into metric_registry values
        ('k1','repeat_purchase_rate','all_time','2026-04-27','2026-06-21','all','all',0.70,true),
        ('k2','repeat_purchase_rate','all_time','2026-04-27','2026-06-21','signup_channel','email',0.72,true),
        ('k3','repeat_purchase_rate','all_time','2026-04-27','2026-06-21','signup_channel','organic',0.68,true),
        ('k4','net_revenue','week','2026-04-27','2026-05-03','all','all',1000,true)"""
    )
    con.execute(
        """create table kpi_dictionary (metric_id varchar, metric_name varchar,
        business_meaning varchar, formula varchar, grain varchar, owner varchar, status varchar)"""
    )
    con.execute(
        """insert into kpi_dictionary values
        ('net_revenue','Net revenue','Money taken.','sum(x)','week','Finance analytics','live'),
        ('average_order_value','Average order value','Spend per order.','a/b','week','Finance analytics','live'),
        ('churn_flag','Churn flag','Gone quiet.','rule','customer','CRM analytics','deferred')"""
    )
    d = FIXTURE_DQ
    con.execute("create table quarantine_orders (order_id varchar, reason_code varchar)")
    con.execute(
        "insert into quarantine_orders select 'o'||i, 'D01_DUPLICATE_ORDER_ROW' "
        f"from range({d['D01']}) t(i)"
    )
    con.execute("create table quarantine_order_items (order_item_id varchar)")
    con.execute(f"insert into quarantine_order_items select 'i'||i from range({d['D02']}) t(i)")
    con.execute(
        """create table stg_orders (order_id varchar, is_guest_order boolean,
        is_nonpositive_completed_amount boolean, is_missing_earn_entry boolean,
        had_thousands_separator boolean)"""
    )
    rows = (
        [("g%d" % i, True, False, False, False) for i in range(d["D03"])]
        + [("n%d" % i, False, True, False, False) for i in range(d["D04"])]
        + [("m%d" % i, False, False, True, False) for i in range(d["D05_orders"])]
        + [("t%d" % i, False, False, False, True) for i in range(d["D12"])]
        + [("ok%d" % i, False, False, False, False) for i in range(20)]
    )
    con.executemany("insert into stg_orders values (?,?,?,?,?)", rows)
    con.execute("create table stg_points_ledger (ledger_id varchar, is_earn_without_order boolean)")
    con.executemany(
        "insert into stg_points_ledger values (?,?)",
        [("l%d" % i, True) for i in range(d["D05_ledger"])] + [("x%d" % i, False) for i in range(9)],
    )
    con.execute(
        """create table stg_customers (customer_id bigint, is_duplicate_account boolean,
        is_signup_ts_shift_corrected boolean, is_test boolean)"""
    )
    cust = (
        [(i, True, False, False) for i in range(d["D06"])]
        + [(100 + i, False, True, False) for i in range(d["D07_customers"])]
        + [(200 + i, False, False, True) for i in range(d["D10_customers"])]
        + [(300 + i, False, False, False) for i in range(5)]
    )
    con.executemany("insert into stg_customers values (?,?,?,?)", cust)
    con.execute("create table stg_events (event_id bigint, is_ts_shift_corrected boolean, is_late_arrival boolean)")
    ev = (
        [(i, True, False) for i in range(d["D07_events"])]
        + [(100 + i, False, True) for i in range(d["D08"])]
        + [(200 + i, False, False) for i in range(5)]
    )
    con.executemany("insert into stg_events values (?,?,?)", ev)
    con.execute(
        "create table gap_report (device varchar, gap_start_date date, gap_end_date date, "
        "gap_days integer, gap_key varchar)"
    )
    con.execute("insert into gap_report values ('android','2026-05-10','2026-05-11',2,'k')")
    con.execute("create table kpi_base_orders_excluded (order_id varchar, reason_code varchar)")
    con.executemany(
        "insert into kpi_base_orders_excluded values (?,?)",
        [("a%d" % i, "D04_NONPOSITIVE_AMOUNT") for i in range(d["D04"])]
        + [("b%d" % i, "D10_TEST_ACCOUNT") for i in range(d["D10_orders"])],
    )
    con.execute("create table stg_redemptions (redemption_id bigint, exceeds_balance boolean)")
    con.executemany(
        "insert into stg_redemptions values (?,?)",
        [(i, True) for i in range(d["D11"])] + [(100 + i, False) for i in range(6)],
    )
    con.close()


@pytest.fixture(scope="session")
def fixture_db(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("db") / "fixture.duckdb"
    build_fixture(path)
    return path


@pytest.fixture(scope="session")
def report_data(fixture_db):
    from acme_exec_report.data import load_report_data

    return load_report_data(fixture_db)
