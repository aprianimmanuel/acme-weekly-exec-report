"""Six static PNG charts (matplotlib, Agg backend) for the email body."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

from .data import ReportData  # noqa: E402

CHART_NAMES = [
    "net_revenue_weekly",
    "average_order_value_weekly",
    "active_customers_30d",
    "retention_by_cohort",
    "repeat_purchase_by_channel",
    "rfm_segments",
]

CHART_TITLES = {
    "net_revenue_weekly": "Net revenue by week",
    "average_order_value_weekly": "Average order value by week",
    "active_customers_30d": "Active customers, rolling 30 days",
    "retention_by_cohort": "Retention by signup cohort",
    "repeat_purchase_by_channel": "Repeat purchase rate by signup channel",
    "rfm_segments": "Buyers per RFM segment",
}

BLUE, ORANGE, GREY, TEAL = "#1F3A5F", "#D1603D", "#8A8F98", "#2A9D8F"
_COMPACT = FuncFormatter(lambda v, _: f"{v / 1000:,.0f}k" if abs(v) >= 1000 else f"{v:,.0f}")


def _style(ax, title: str):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=BLUE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#E5E7EB", linewidth=0.8)
    ax.set_axisbelow(True)


def _save(fig, path: Path):
    fig.text(0.01, 0.01, "Synthetic data", fontsize=7, color=GREY)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=110)
    plt.close(fig)


def _fig():
    return plt.subplots(figsize=(6.4, 3.3))


def render_charts(d: ReportData, out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    w = d.weekly
    x = pd.to_datetime(w["week_start"])
    paths = {n: out / f"{n}.png" for n in CHART_NAMES}

    fig, ax = _fig()
    colors = [BLUE if c else GREY for c in w["is_complete_week"]]
    ax.bar(x, w["net_revenue"], width=5, color=colors)
    ax.yaxis.set_major_formatter(_COMPACT)
    ax.set_ylabel("Net revenue")
    _style(ax, CHART_TITLES["net_revenue_weekly"])
    _save(fig, paths["net_revenue_weekly"])

    fig, ax = _fig()
    ax.plot(x, w["average_order_value"], color=ORANGE, marker="o", markersize=3)
    ax.set_ylabel("Average order value")
    ax.set_ylim(bottom=0)
    _style(ax, CHART_TITLES["average_order_value_weekly"])
    _save(fig, paths["average_order_value_weekly"])

    fig, ax = _fig()
    dd = d.daily.dropna(subset=["active_customers_30d"])
    ax.plot(pd.to_datetime(dd["report_date"]), dd["active_customers_30d"], color=TEAL)
    ax.yaxis.set_major_formatter(_COMPACT)
    ax.set_ylabel("Active customers")
    _style(ax, CHART_TITLES["active_customers_30d"])
    _save(fig, paths["active_customers_30d"])

    fig, ax = _fig()
    r = d.retention.dropna(subset=["retention_30d"])
    labels = pd.to_datetime(r["cohort_month"]).dt.strftime("%b %Y")
    pos = range(len(r))
    bw = 0.27
    for k, (col, color, lab) in enumerate(
        [
            ("retention_30d", BLUE, "Days 0-30"),
            ("retention_60d", ORANGE, "Days 31-60"),
            ("retention_90d", TEAL, "Days 61-90"),
        ]
    ):
        ax.bar([p + (k - 1) * bw for p in pos], r[col].fillna(0), width=bw, color=color, label=lab)
    ax.set_xticks(list(pos), labels, rotation=0, fontsize=8)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper right")
    _style(ax, CHART_TITLES["retention_by_cohort"])
    _save(fig, paths["retention_by_cohort"])

    fig, ax = _fig()
    c = d.repeat_by_channel
    ax.bar(c["signup_channel"], c["repeat_purchase_rate"], color=BLUE)
    ax.axhline(d.repeat_overall, color=ORANGE, linestyle="--", linewidth=1.2)
    ax.text(
        len(c) - 0.5,
        d.repeat_overall,
        f" all: {d.repeat_overall:.1%}",
        color=ORANGE,
        fontsize=8,
        va="bottom",
        ha="right",
    )
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    _style(ax, CHART_TITLES["repeat_purchase_by_channel"])
    _save(fig, paths["repeat_purchase_by_channel"])

    fig, ax = _fig()
    f = d.rfm.sort_values("customers")
    ax.barh(f["rfm_segment"], f["customers"], color=BLUE)
    ax.xaxis.set_major_formatter(_COMPACT)
    ax.grid(axis="x", color="#E5E7EB")
    ax.grid(axis="y", visible=False)
    _style(ax, CHART_TITLES["rfm_segments"])
    ax.grid(axis="y", visible=False)
    _save(fig, paths["rfm_segments"])
    return [paths[n] for n in CHART_NAMES]
