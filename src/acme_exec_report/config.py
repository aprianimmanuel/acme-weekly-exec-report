"""Paths and environment settings. Nothing secret is read here."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def default_db_path() -> Path:
    """The DuckDB built by the sibling acme-kpi-layer repo (read-only input)."""
    return REPO_ROOT.parent / "acme-kpi-layer" / "data" / "acme.duckdb"


def default_out_dir() -> Path:
    return REPO_ROOT / "out"
