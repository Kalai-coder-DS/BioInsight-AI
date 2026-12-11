"""Cached readers used by the Streamlit pages (files are read once per session)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st


@st.cache_data(max_entries=16, show_spinner="Loading processed data...")
def load_table(path: str, mtime: float) -> pd.DataFrame:
    """mtime is part of the cache key, so a re-run of preprocessing refreshes the cache."""
    return pd.read_parquet(path)


@st.cache_data(max_entries=16)
def load_json(path: str, mtime: float) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def processed_paths(out_dir: Path, accession: str) -> dict[str, Path]:
    return {
        "genes": out_dir / f"{accession}_expression_genes.parquet",
        "samples": out_dir / f"{accession}_samples.parquet",
        "report": out_dir / f"{accession}_qc_report.json",
    }


def read_if_present(path: Path, kind: str):
    if not path.exists():
        return None
    mtime = path.stat().st_mtime
    return load_json(str(path), mtime) if kind == "json" else load_table(str(path), mtime)
