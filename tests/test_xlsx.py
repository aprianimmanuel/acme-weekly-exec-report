import pandas as pd
from openpyxl import load_workbook

from acme_exec_report.xlsx import SHEETS, write_workbook

KPI_SHEETS = [
    "Net Revenue",
    "Active Customers",
    "Avg Order Value",
    "Retention",
    "Repeat Purchase",
    "RFM Segments",
]


def test_sheet_names_are_exact(report_data, tmp_path):
    p = write_workbook(report_data, tmp_path / "r.xlsx")
    wb = load_workbook(p)
    assert wb.sheetnames == ["Executive Summary", *KPI_SHEETS, "Data Quality", "Definitions"]
    assert wb.sheetnames == SHEETS
    for banned in ("Liability", "Float", "Network", "Earn"):
        assert not any(banned in n for n in wb.sheetnames)


def test_kpi_sheet_numbers_match_the_rpt_tables(report_data, tmp_path):
    p = write_workbook(report_data, tmp_path / "r.xlsx")
    rev = pd.read_excel(p, sheet_name="Net Revenue", header=3)
    assert list(rev["Net revenue"]) == list(report_data.weekly["net_revenue"])
    ret = pd.read_excel(p, sheet_name="Retention", header=3)
    assert ret["30-day retention"].iloc[0] == 0.40
    rfm = pd.read_excel(p, sheet_name="RFM Segments", header=3)
    assert set(rfm["Segment"]) == {"champions", "loyal", "hibernating"}


def test_data_quality_sheet_lists_twelve_checks(report_data, tmp_path):
    p = write_workbook(report_data, tmp_path / "r.xlsx")
    dq = pd.read_excel(p, sheet_name="Data Quality", header=3)
    assert list(dq["Check"]) == [f"D{i:02d}" for i in range(1, 13)]


def test_definitions_sheet_matches_dictionary(report_data, tmp_path):
    p = write_workbook(report_data, tmp_path / "r.xlsx")
    df = pd.read_excel(p, sheet_name="Definitions", header=3)
    assert list(df["Metric"]) == list(report_data.definitions["metric_name"])


def test_summary_sheet_labels_data_as_synthetic(report_data, tmp_path):
    wb = load_workbook(write_workbook(report_data, tmp_path / "r.xlsx"))
    text = " ".join(str(c.value) for row in wb["Executive Summary"].iter_rows() for c in row)
    assert "synthetic" in text.lower()
