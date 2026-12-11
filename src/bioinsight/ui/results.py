"""One cached loader for the summary pages (Home, AI interpretation, Report).

Every summary page shows the same numbers because they all come from this function. The cache
key includes file modification times, so re-running preprocessing or training refreshes it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import streamlit as st

from bioinsight.analysis import genes as ga
from bioinsight.analysis import interpret as it
from bioinsight.analysis.stats import complete_pairs, run_de
from bioinsight.config import Settings

ML_FILES = ("ml_summary.json", "ml_cv_summary.parquet", "ml_external.parquet")


@dataclass
class Results:
    findings: list
    primary_de: pd.DataFrame
    validation_de: pd.DataFrame
    candidates: pd.DataFrame
    datasets: pd.DataFrame
    ml_summary: dict | None = None
    ml_cv: pd.DataFrame | None = None
    ml_external: pd.DataFrame | None = None
    settings_used: dict = field(default_factory=dict)


def data_files(settings: Settings) -> list[Path]:
    proc = settings.paths["processed_data"]
    return [proc / f"{ds.accession}_{kind}.parquet" for ds in (settings.primary_dataset, settings.validation_dataset)
            for kind in ("expression_genes", "samples")]


def data_ready(settings: Settings) -> bool:
    return all(p.exists() for p in data_files(settings))


def ml_ready(settings: Settings) -> bool:
    return all((settings.paths["results"] / n).exists() for n in ML_FILES)


def _mtime(paths) -> float:
    return max((p.stat().st_mtime for p in paths if p.exists()), default=0.0)


@st.cache_data(max_entries=4, show_spinner="Gathering every result (a few seconds the first time)...")
def _load(files: tuple[str, ...], results_dir: str, accs: tuple[str, str], alpha: float, min_fc: float,
          data_mtime: float, ml_mtime: float) -> Results:
    pg, ps, vg, vs = (pd.read_parquet(f) for f in files)
    p_acc, v_acc = accs
    p_de = run_de(pg, ps, paired=True, alpha=alpha, min_abs_log2fc=min_fc).table
    v_de = run_de(vg, vs, paired=False, alpha=alpha, min_abs_log2fc=min_fc).table
    cand = ga.candidate_table(p_de, pg, ps, v_de, vg, vs, ga.CandidateCriteria(alpha=alpha, min_abs_log2fc=min_fc))
    ml = None
    out = Results([], p_de, v_de, cand, pd.DataFrame())
    if ml_mtime:
        rd = Path(results_dir)
        out.ml_summary = json.loads((rd / ML_FILES[0]).read_text(encoding="utf-8"))
        out.ml_cv = pd.read_parquet(rd / ML_FILES[1])
        out.ml_external = pd.read_parquet(rd / ML_FILES[2])
        ml = (out.ml_summary, out.ml_cv, out.ml_external)
    out.findings = it.build_findings(p_acc, pg, ps, v_acc, vg, vs, alpha=alpha, min_fc=min_fc, ml=ml)
    rows = []
    for acc, role, g, s in ((p_acc, "Primary (paired)", pg, ps), (v_acc, "Validation (unpaired)", vg, vs)):
        rows.append({"Dataset": acc, "Role": role, "Tumour": int((s["label"] == "Tumour").sum()),
                     "Normal": int((s["label"] == "Normal").sum()), "Complete pairs": len(complete_pairs(s)),
                     "Genes": int(g.shape[0])})
    out.datasets = pd.DataFrame(rows)
    out.settings_used = {"fdr_alpha": alpha, "min_abs_log2_fold_change": min_fc}
    return out


def load_results(settings: Settings) -> Results | None:
    """All summary results, or None when the processed data are missing."""
    if not data_ready(settings):
        return None
    files = data_files(settings)
    rd = settings.paths["results"]
    ml_m = _mtime([rd / n for n in ML_FILES]) if ml_ready(settings) else 0.0
    return _load(tuple(str(f) for f in files), str(rd),
                 (settings.primary_dataset.accession, settings.validation_dataset.accession),
                 settings.fdr_alpha, settings.min_abs_log2_fold_change, _mtime(files), ml_m)
