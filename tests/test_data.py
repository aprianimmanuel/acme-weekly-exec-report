import datetime as dt

import duckdb
import pytest

from acme_exec_report.data import DataError, load_report_data
from conftest import FIXTURE_DQ, FIXTURE_REVENUE


def test_report_week_is_latest_complete_week(report_data):
    # fixture has 8 weeks, the 8th is incomplete
    assert report_data.report_week_start == dt.date(2026, 4, 27) + dt.timedelta(days=7 * 6)
    assert report_data.report_week_end == report_data.report_week_start + dt.timedelta(days=6)


def test_weekly_values_are_passed_through_unchanged(report_data):
    w = report_data.weekly
    assert list(w["net_revenue"]) == FIXTURE_REVENUE
    assert w["week_start"].is_monotonic_increasing


def test_summary_uses_rpt_values_and_prior_week(report_data):
    s = report_data.summary
    assert s["net_revenue"]["value"] == FIXTURE_REVENUE[6]
    assert s["net_revenue"]["prior"] == FIXTURE_REVENUE[5]
    assert s["average_order_value"]["value"] == pytest.approx(FIXTURE_REVENUE[6] / 31.0)
    assert s["active_customers_30d"]["value"] == 560.0
    assert s["repeat_purchase_rate"]["value"] == 0.70
    assert s["repeat_purchase_rate"]["prior"] is None


def test_repeat_purchase_overall_and_channels(report_data):
    assert report_data.repeat_overall == 0.70
    assert dict(
        zip(
            report_data.repeat_by_channel["signup_channel"],
            report_data.repeat_by_channel["repeat_purchase_rate"],
            strict=True,
        )
    ) == {"email": 0.72, "organic": 0.68}


def test_data_quality_has_the_twelve_checks(report_data):
    dq = report_data.data_quality
    assert list(dq["check_id"]) == [f"D{i:02d}" for i in range(1, 13)]
    rows = dict(zip(dq["check_id"], dq["rows_affected"], strict=True))
    d = FIXTURE_DQ
    assert rows["D01"] == d["D01"]
    assert rows["D02"] == d["D02"]
    assert rows["D03"] == d["D03"]
    assert rows["D04"] == d["D04"]
    assert rows["D05"] == d["D05_ledger"] + d["D05_orders"]
    assert rows["D06"] == d["D06"]
    assert rows["D07"] == d["D07_events"] + d["D07_customers"]
    assert rows["D08"] == d["D08"]
    assert rows["D09"] == d["D09"]
    assert rows["D10"] == d["D10_customers"] + d["D10_orders"]
    assert rows["D11"] == d["D11"]
    assert rows["D12"] == d["D12"]
    assert set(dq.columns) >= {
        "check_id",
        "defect",
        "rows_affected",
        "detail",
        "treatment",
        "status",
    }


def test_definitions_come_from_the_dictionary(report_data):
    assert list(report_data.definitions["metric_id"]) == [
        "net_revenue",
        "average_order_value",
        "churn_flag",
    ]


def test_database_is_opened_read_only(fixture_db):
    load_report_data(fixture_db)
    con = duckdb.connect(str(fixture_db), read_only=True)
    assert con.execute("select count(*) from rpt_executive_weekly").fetchone()[0] == 8


def test_missing_database_gives_a_clear_error(tmp_path):
    with pytest.raises(DataError, match="make kpi-layer"):
        load_report_data(tmp_path / "nope.duckdb")
