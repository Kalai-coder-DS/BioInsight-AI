"""Tests for Phase 9: workflow status, glossary and report builder (SYNTHETIC data only)."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest

from bioinsight import glossary, report
from bioinsight.analysis import interpret as it
from bioinsight.config import get_settings
from bioinsight.dashboard import next_step, workflow_status
from tests.test_eda import synthetic

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ workflow status

@pytest.fixture()
def empty_project(tmp_path, monkeypatch):
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    monkeypatch.setenv("BIOINSIGHT_CONFIG", str(tmp_path / "config.yaml"))
    s = get_settings()
    for p in s.paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return s


def test_workflow_starts_with_download(empty_project):
    steps = workflow_status(empty_project)
    assert len(steps) == 5 and not any(s.done for s in steps)
    assert next_step(steps).name.startswith("Download")
    assert next_step(steps).command.startswith(r".\.venv\Scripts\python.exe scripts")


def test_workflow_advances_as_files_appear(empty_project):
    s = empty_project
    (s.paths["raw_data"] / "manifest.json").write_text(json.dumps(
        {f"{s.primary_dataset.accession}_series_matrix.txt.gz": {}, f"{s.validation_dataset.accession}_x": {}}))
    assert next_step(workflow_status(s)).name.startswith("Clean")
    for acc in (s.primary_dataset.accession, s.validation_dataset.accession):
        for kind in ("expression_genes", "samples"):
            (s.paths["processed_data"] / f"{acc}_{kind}.parquet").write_bytes(b"x")
        (s.paths["results"] / f"{acc}_differential_expression.parquet").write_bytes(b"x")
    (s.paths["results"] / "ml_summary.json").write_text("{}")
    assert next_step(workflow_status(s)).name.startswith("Write the interpretation")
    (s.paths["results"] / "interpretation.md").write_text("x")
    assert next_step(workflow_status(s)) is None


def test_broken_manifest_is_not_a_crash(empty_project):
    (empty_project.paths["raw_data"] / "manifest.json").write_text("{not json")
    assert workflow_status(empty_project)[0].done is False


# ------------------------------------------------------------------ glossary

def test_glossary_entries_complete_and_unique():
    names = [t.term.lower() for t in glossary.TERMS]
    assert len(names) == len(set(names)) and len(names) >= 40
    for t in glossary.TERMS:
        assert t.category in glossary.CATEGORIES and t.plain and t.technical and t.page


def test_glossary_has_no_study_results():
    """Definitions must be general: no precise values (3+ decimals) that look like study results."""
    for t in glossary.TERMS:
        assert not re.search(r"\b0\.\d{3,}\b", t.plain + t.technical), t.term


def test_glossary_search():
    assert any(t.term.startswith("False discovery") for t in glossary.search("q-value"))
    assert glossary.search("auc", [glossary.BIOLOGY]) == []
    assert len(glossary.search("")) == len(glossary.TERMS)
    assert glossary.search("zzzz-not-a-term") == []


# ------------------------------------------------------------------ report

@pytest.fixture(scope="module")
def results():
    from bioinsight.analysis import genes as ga
    from bioinsight.analysis.stats import run_de
    from bioinsight.ui.results import Results
    import pandas as pd
    pg, ps = synthetic(n_genes=300, n_patients=12)
    vg, vs = synthetic(n_genes=300, n_patients=8, seed=1)
    pde = run_de(pg, ps, paired=True, alpha=0.05, min_abs_log2fc=1.0).table
    vde = run_de(vg, vs, paired=False, alpha=0.05, min_abs_log2fc=1.0).table
    cand = ga.candidate_table(pde, pg, ps, vde, vg, vs, ga.CandidateCriteria())
    findings = it.build_findings("GSE19804", pg, ps, "GSE10072", vg, vs, alpha=0.05, min_fc=1.0)
    datasets = pd.DataFrame([{"Dataset": "GSE19804", "Tumour": 12}])
    return Results(findings, pde, vde, cand, datasets, settings_used={"fdr_alpha": 0.05,
                                                                       "min_abs_log2_fold_change": 1.0})


def test_report_contains_all_sections(results):
    html, md = report.build_report(results, project="BioInsight AI", version="0.9.0",
                                   generated_at=datetime(2026, 12, 10, tzinfo=timezone.utc))
    for title in report.SECTIONS.values():
        assert title in html and f"## {title}" in md
    assert html.startswith("<!DOCTYPE html>") and html.endswith("</html>")
    assert "not a diagnostic test" in html and "2026-12-10 00:00 UTC" in md
    assert "Models have not been trained yet" in md                 # no ML in this fixture


def test_report_text_is_the_checked_findings(results):
    _, md = report.build_report(results, project="X", version="0", sections=["findings"])
    for f in results.findings:
        assert f.text in md
    assert "## Datasets" not in md                                  # only chosen sections


def test_report_escapes_html(results):
    results.findings.append(it.Finding("x", it.CAVEAT, "<script>alert(1)</script>", "a < b & c", "t", {}, "s"))
    try:
        html, _ = report.build_report(results, project="P", version="0", sections=["findings"])
    finally:
        results.findings.pop()
    assert "<script>" not in html and "&lt;script&gt;" in html and "a &lt; b &amp; c" in html


def test_top_genes_table_matches_de(results):
    t = report.top_genes_table(results.primary_de)
    sig = results.primary_de[results.primary_de["significant"]]
    assert set(t["Gene"]) <= set(sig.index) and len(t) <= 30
    assert (t["q-value"] < 0.05).all()
