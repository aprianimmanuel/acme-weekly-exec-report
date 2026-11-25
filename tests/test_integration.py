"""Against the real acme-kpi-layer DuckDB. Skipped when it is not built."""

import json
import os
from pathlib import Path

import duckdb
import pytest

from acme_exec_report.config import default_db_path
from acme_exec_report.data import load_report_data

DB = Path(os.environ.get("ACME_KPI_DB", default_db_path()))
TRUTH = Path(os.environ.get("ACME_TRUTH_PATH", "../acme-rewards-data/out/truth")) / "truth.json"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not DB.exists(), reason="acme-kpi-layer DuckDB not built"),
]


@pytest.fixture(scope="module")
def real():
    return load_report_data(DB)


def test_weekly_equals_sum_of_daily(real):
    con = duckdb.connect(str(DB), read_only=True)
    n = con.execute(
        """select count(*) from rpt_executive_weekly w where abs(w.net_revenue -
        (select sum(net_revenue) from rpt_marketing_daily d
         where d.report_date between w.week_start and w.week_end)) > 0.005"""
    ).fetchone()[0]
    assert n == 0


def test_totals_reconcile_to_truth_through_the_d04_bridge(real):
    total = round(float(real.weekly["net_revenue"].sum()), 2)
    orders = int(real.weekly["completed_orders"].sum())
    assert total == 3354575.86
    assert orders == 84931
    if TRUTH.exists():
        head = json.loads(TRUTH.read_text())["headline"]
        assert round(total + 2707.47, 2) == head["revenue"]
        assert orders + 90 == head["completed_orders"]


def test_dq_counts_match_documented_defects(real):
    rows = dict(zip(real.data_quality["check_id"], real.data_quality["rows_affected"], strict=True))
    assert rows == {
        "D01": 723,
        "D02": 426,
        "D03": 271,
        "D04": 90,
        "D05": 389 + 452,
        "D06": 252,
        "D07": 11992 + 840,
        "D08": 8994,
        "D09": 1,
        "D10": 210 + 753,
        "D11": 37,
        "D12": 50,
    }


def test_summary_is_the_latest_rpt_row(real):
    s = real.summary
    assert s["net_revenue"]["value"] == 157670.77
    assert s["active_customers_30d"]["value"] == 10027.0
    assert real.report_week_end.isoformat() == "2026-11-01"
