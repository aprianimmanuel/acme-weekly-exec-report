from acme_exec_report.charts import CHART_NAMES, render_charts
from acme_exec_report.plotly_html import write_interactive_html


def test_six_pngs(report_data, tmp_path):
    paths = render_charts(report_data, tmp_path)
    assert [p.name for p in paths] == [f"{n}.png" for n in CHART_NAMES]
    assert len(paths) == 6
    for p in paths:
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        assert p.stat().st_size > 5_000


def test_plotly_html_is_self_contained(report_data, tmp_path):
    p = write_interactive_html(report_data, tmp_path / "i.html")
    html = p.read_text()
    assert "Plotly.newPlot" in html
    assert "<script src=" not in html  # no external script: works offline
    assert "synthetic" in html.lower()
