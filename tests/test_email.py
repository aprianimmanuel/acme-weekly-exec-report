import re

from acme_exec_report.charts import render_charts
from acme_exec_report.email_builder import build_message
from acme_exec_report.plotly_html import write_interactive_html
from acme_exec_report.xlsx import write_workbook


def _msg(report_data, tmp_path):
    pngs = render_charts(report_data, tmp_path)
    xlsx = write_workbook(report_data, tmp_path / "r.xlsx")
    html = write_interactive_html(report_data, tmp_path / "i.html")
    return build_message(
        report_data, pngs, xlsx, html, sender="reports@example.test", to=["exec@example.test"]
    )


def test_every_cid_reference_has_a_part(report_data, tmp_path):
    msg = _msg(report_data, tmp_path)
    body = msg.get_body(preferencelist=("html",)).get_content()
    refs = set(re.findall(r'src="cid:([^"]+)"', body))
    assert len(refs) == 6
    related = {p["Content-ID"].strip("<>") for p in msg.walk() if p["Content-ID"]}
    assert refs == related


def test_no_scripts_in_email_body(report_data, tmp_path):
    body = _msg(report_data, tmp_path).get_body(preferencelist=("html",)).get_content()
    assert "<script" not in body.lower()
    assert "http://" not in body and "https://" not in body


def test_attachments_and_headers(report_data, tmp_path):
    msg = _msg(report_data, tmp_path)
    names = sorted(p.get_filename() for p in msg.iter_attachments())
    assert names == ["acme-weekly-report.xlsx", "acme-weekly-report-interactive.html"][
        ::-1
    ] or names == sorted(["acme-weekly-report.xlsx", "acme-weekly-report-interactive.html"])
    assert msg["To"] == "exec@example.test"
    assert "synthetic" in msg["Subject"].lower()
    assert msg.get_body(preferencelist=("plain",)) is not None


def test_body_numbers_match_the_summary(report_data, tmp_path):
    body = _msg(report_data, tmp_path).get_body(preferencelist=("html",)).get_content()
    assert "1,600" in body  # fixture net revenue of the report week
