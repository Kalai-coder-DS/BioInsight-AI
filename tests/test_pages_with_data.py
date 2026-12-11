"""Run the data pages against SYNTHETIC processed files in a temporary project folder.

The synthetic files use the real accession names only so the pages find them; they live
in pytest's temporary directory and never touch the real data/ folder.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tests.test_eda import synthetic

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def synthetic_project(tmp_path, monkeypatch):
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    processed = tmp_path / "data" / "processed"
    processed.mkdir(parents=True)
    for acc, n in (("GSE19804", 12), ("GSE10072", 8)):
        genes, samples = synthetic(n_genes=400, n_patients=n)
        genes.to_parquet(processed / f"{acc}_expression_genes.parquet")
        samples.assign(title="SYNTHETIC", label_evidence="synthetic").to_parquet(
            processed / f"{acc}_samples.parquet")
        report = {"samples_total": len(samples), "samples_by_label": {"Normal": n, "Tumour": n},
                  "genes": 400, "probes_in_matrix": 500, "missing_values_total": 0, "warnings": [],
                  "notes": ["SYNTHETIC test report"], "pairing": {"patients": n, "complete_pairs": n},
                  "duplicate_probe_ids": 0, "identical_sample_pairs": [], "value_range_before": [2.0, 14.0],
                  "log2_applied": False, "log2_rule": "synthetic", "probes_removed_missing": 0,
                  "annotation_probes": 500, "annotation_no_symbol": 50, "annotation_multi_symbol": 50,
                  "probes_mapped": 400}
        (processed / f"{acc}_qc_report.json").write_text(json.dumps(report))
    monkeypatch.setenv("BIOINSIGHT_CONFIG", str(tmp_path / "config.yaml"))
    monkeypatch.chdir(ROOT)
    return tmp_path


@pytest.mark.parametrize("page", ["app_pages/eda.py", "app_pages/data_processing.py", "app_pages/home.py", "app_pages/statistics.py", "app_pages/gene_explorer.py", "app_pages/machine_learning.py", "app_pages/interpretation.py",
                                  "app_pages/report.py", "app_pages/glossary.py"])
def test_page_renders_with_data(synthetic_project, page):
    at = AppTest.from_file(str(ROOT / page), default_timeout=60).run()
    assert not at.exception, at.exception


def test_eda_validation_dataset_and_controls(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/eda.py"), default_timeout=60).run()
    at.radio[0].set_value(at.radio[0].options[1]).run()
    assert not at.exception
    at.toggle[1].set_value(True).run()   # scale genes
    assert not at.exception
    assert len(at.tabs) == 5


def test_statistics_page_tabs_and_filters(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/statistics.py"), default_timeout=60).run()
    assert not at.exception
    assert len(at.tabs) == 5
    at.text_input[0].set_value("G1").run()
    assert not at.exception
    at.radio[0].set_value(at.radio[0].options[1]).run()   # validation dataset, unpaired
    assert not at.exception


def test_gene_explorer_interactions(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/gene_explorer.py"), default_timeout=60).run()
    assert not at.exception
    at.text_input[0].set_value("G1").run()
    assert not at.exception
    at.text_input[0].set_value("NOT_A_GENE").run()
    assert not at.exception and any("No gene matching" in w.value for w in at.warning)
    genes_used = next(r for r in at.radio if r.label == "Genes used")
    genes_used.set_value(genes_used.options[1]).run()       # circular clustering option
    assert not at.exception


def test_ml_page_train_button_then_results(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/machine_learning.py"), default_timeout=180).run()
    assert not at.exception
    at.button[0].click().run()
    assert not at.exception
    at = AppTest.from_file(str(ROOT / "app_pages/machine_learning.py"), default_timeout=60).run()
    assert not at.exception and len(at.tabs) == 6


def test_interpretation_page_tabs_gene_lookup_and_ml(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/interpretation.py"), default_timeout=60).run()
    assert not at.exception and len(at.tabs) == 6
    assert not at.error                                     # number check passed
    at.toggle[0].set_value(True).run()                      # technical wording
    assert not at.exception
    at.text_input[0].set_value("G1").run()
    assert not at.exception
    at.text_input[0].set_value("NOT_A_GENE").run()
    assert any("No gene matching" in w.value for w in at.warning)
    assert at.button[0].disabled                            # AI rewording off by default
    # train models, then the page adds the model findings
    AppTest.from_file(str(ROOT / "app_pages/machine_learning.py"), default_timeout=180).run().button[0].click().run()
    at = AppTest.from_file(str(ROOT / "app_pages/interpretation.py"), default_timeout=60).run()
    assert not at.exception and not at.error
    assert any("model can learn" in m.value for m in at.markdown)


def test_interpret_script_writes_report(synthetic_project, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("interpret_script", ROOT / "scripts" / "interpret.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "Number check: PASSED" in out and "No saved model results" in out
    report = (synthetic_project / "results" / "interpretation.md").read_text(encoding="utf-8")
    assert "## Caveats and limits" in report


def test_home_dashboard_with_data(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/home.py"), default_timeout=60).run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Key messages" in " ".join(h.value for h in at.subheader) and "Genes clearly changed" in text
    assert any("statistics" in c.value for c in at.code)       # next step: run_statistics


def test_report_page_sections_and_downloads(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/report.py"), default_timeout=60).run()
    assert not at.exception
    at.multiselect[0].set_value([]).run()
    assert any("at least one section" in w.value for w in at.warning)
    at.multiselect[0].set_value(["summary", "genes"]).run()
    assert not at.exception


def test_glossary_page_search(synthetic_project):
    at = AppTest.from_file(str(ROOT / "app_pages/glossary.py"), default_timeout=30).run()
    assert not at.exception
    at.text_input[0].set_value("leakage").run()
    assert any(e.label == "Data leakage" for e in at.expander)
    at.text_input[0].set_value("zzzz").run()
    assert any("No term matches" in w.value for w in at.warning)
