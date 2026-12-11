"""End-to-end test: the whole pipeline on SYNTHETIC raw GEO files in a temporary project.

raw files + manifest -> preprocess.py -> run_statistics.py -> train_models.py -> interpret.py
-> report -> full Streamlit app. Nothing here touches the real data/ folder or the internet.
The synthetic files reuse the real accession names only so the scripts find them.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from tests.conftest import write_annotation, write_series_matrix

ROOT = Path(__file__).resolve().parents[1]
N_PROBES, N_EFFECT = 400, 40


def _script(name: str):
    spec = importlib.util.spec_from_file_location(f"script_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _raw_dataset(raw: Path, accession: str, platform: str, n_tumour: int, n_normal: int, seed: int) -> dict:
    """SYNTHETIC series matrix (un-logged scale) with a built-in tumour effect on the first genes."""
    rng = np.random.default_rng(seed)
    titles = [f"Patient {i + 1} tumour sample" for i in range(n_tumour)] + \
             [f"Patient {i + 1} normal sample" for i in range(n_normal)]
    tissues = ["tissue: lung tumour"] * n_tumour + ["tissue: adjacent normal lung"] * n_normal
    probes = [f"{i}_at" for i in range(N_PROBES)] + ["AFFX-ctrl_at"]
    base = rng.normal(8, 1.5, size=(len(probes), 1))
    logged = base + rng.normal(0, 0.4, size=(len(probes), len(titles)))
    logged[:N_EFFECT, :n_tumour] += 2.0
    series = write_series_matrix(raw / f"{accession}_series_matrix.txt.gz", accession=accession, platform=platform,
                                 titles=titles, tissues=tissues, probes=probes, values=2 ** logged)
    annot = write_annotation(raw / f"{platform}.annot",
                             rows=[(p, f"GENE{i}") for i, p in enumerate(probes[:-1])] + [(probes[-1], "")])
    out = {}
    for path, acc, kind in ((series, accession, "series_matrix"), (annot, platform, "annotation")):
        out[path.name] = {"accession": acc, "kind": kind, "url": "synthetic://test", "path": path.name,
                          "size_bytes": path.stat().st_size,
                          "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                          "downloaded_at": "SYNTHETIC"}
    return out


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = tmp_path_factory.mktemp("e2e")
    shutil.copy(ROOT / "config.yaml", root / "config.yaml")
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    manifest = {**_raw_dataset(raw, "GSE19804", "GPL570", 12, 12, seed=1),
                **_raw_dataset(raw, "GSE10072", "GPL96", 10, 8, seed=2)}
    (raw / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    mp = pytest.MonkeyPatch()
    mp.setenv("BIOINSIGHT_CONFIG", str(root / "config.yaml"))
    mp.chdir(ROOT)
    yield root
    mp.undo()


def test_full_pipeline(project, capsys):
    # 1. preprocess
    assert _script("preprocess").main([]) == 0
    out = capsys.readouterr().out
    assert "GSE19804" in out and "GSE10072" in out and "[FAIL]" not in out
    proc = project / "data" / "processed"
    report = json.loads((proc / "GSE19804_qc_report.json").read_text())
    assert report["samples_by_label"] == {"Tumour": 12, "Normal": 12}
    assert report["log2_applied"] is True and report["genes"] == N_PROBES      # control probe dropped
    assert report["pairing"]["complete_pairs"] == 12

    # 2. statistics: the built-in effect is found, and only there
    assert _script("run_statistics").main() == 0
    summary = json.loads((project / "results" / "GSE19804_de_summary.json").read_text())
    assert summary["higher_in_tumour"] == N_EFFECT and summary["lower_in_tumour"] == 0
    rep = json.loads((project / "results" / "replication.json").read_text())
    assert rep["same_direction"] == rep["measured_in_validation"] == N_EFFECT

    # 3. models: beat the baseline on the external dataset
    assert _script("train_models").main() == 0
    ml = json.loads((project / "results" / "ml_summary.json").read_text())
    assert ml["meta"]["n_test"] == 18 and len(list((project / "models").glob("*.joblib"))) == 4

    # 4. interpretation: every number traced
    assert _script("interpret").main() == 0
    assert "Number check: PASSED" in capsys.readouterr().out
    md = (project / "results" / "interpretation.md").read_text(encoding="utf-8")
    assert "## Caveats and limits" in md and "It still works on a different study" in md

    # 5. every workflow step is now done
    from bioinsight.config import get_settings
    from bioinsight.dashboard import next_step, workflow_status
    assert next_step(workflow_status(get_settings())) is None

    # 6. the report builds from the same results
    from bioinsight.report import SECTIONS, build_report
    from bioinsight.ui.results import load_results
    res = load_results(get_settings())
    html, _ = build_report(res, project="BioInsight AI", version="test")
    assert all(t in html for t in SECTIONS.values()) and "Models have not been trained yet" not in html

    # 7. the run was logged
    log = project / "logs" / "bioinsight.log"
    assert not log.exists() or "crashed" not in log.read_text(encoding="utf-8")


def test_app_runs_on_pipeline_output(project):
    """The whole app (navigation + Home) on the files produced above."""
    if not (project / "results" / "interpretation.md").exists():
        pytest.skip("depends on test_full_pipeline")
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    assert not at.exception, at.exception
    assert any("Every step has been run" in s.value for s in at.success)


def test_preprocess_without_raw_files_fails_cleanly(tmp_path, monkeypatch, capsys):
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    monkeypatch.setenv("BIOINSIGHT_CONFIG", str(tmp_path / "config.yaml"))
    assert _script("preprocess").main([]) != 0
    assert "Raw files not found" in capsys.readouterr().out


# ------------------------------------------------------------------ in-app pipeline ("Set up data now")

@pytest.fixture()
def raw_project(tmp_path, monkeypatch):
    shutil.copy(ROOT / "config.yaml", tmp_path / "config.yaml")
    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    manifest = {**_raw_dataset(raw, "GSE19804", "GPL570", 12, 12, seed=1),
                **_raw_dataset(raw, "GSE10072", "GPL96", 10, 8, seed=2)}
    (raw / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setenv("BIOINSIGHT_CONFIG", str(tmp_path / "config.yaml"))
    monkeypatch.chdir(ROOT)
    return tmp_path


def test_pipeline_runs_remaining_steps_in_app(raw_project):
    from bioinsight import pipeline
    from bioinsight.config import get_settings
    s = get_settings()
    assert pipeline.remaining_steps(s)[0] == "Clean and check the data"     # download already done
    seen = []
    results = pipeline.run_remaining(s, on_step=seen.append)
    assert [r.step for r in results] == seen and len(results) == 4
    assert all(r.ok for r in results), [r.output for r in results if not r.ok]
    assert "Number check: PASSED" in results[-1].output
    assert pipeline.remaining_steps(s) == []
    assert not (s.paths["results"] / pipeline.LOCK_NAME).exists()          # lock released


def test_pipeline_stops_at_first_failure(raw_project, monkeypatch):
    from bioinsight import pipeline
    from bioinsight.config import get_settings
    monkeypatch.setattr(pipeline, "run_script", lambda script: (1, f"[FAIL] {script} broke"))
    results = pipeline.run_remaining(get_settings())
    assert len(results) == 1 and not results[0].ok and "preprocess broke" in results[0].output


def test_pipeline_lock_blocks_second_run_and_clears_stale(raw_project):
    import os
    import time as _time

    from bioinsight import pipeline
    from bioinsight.config import get_settings
    res_dir = get_settings().paths["results"]
    with pipeline.pipeline_lock(res_dir):
        with pytest.raises(pipeline.PipelineBusy):
            with pipeline.pipeline_lock(res_dir):
                pass
    lock = res_dir / pipeline.LOCK_NAME
    lock.write_text("left by a crash")
    old = _time.time() - pipeline.STALE_AFTER_S - 10
    os.utime(lock, (old, old))
    with pipeline.pipeline_lock(res_dir):                                  # stale lock is replaced
        pass


def test_script_exception_is_reported_not_raised(raw_project, monkeypatch):
    from bioinsight import pipeline

    class Boom:
        @staticmethod
        def main():
            raise ValueError("bad input")
    monkeypatch.setattr(pipeline, "_load", lambda script: Boom)
    code, out = pipeline.run_script("anything")
    assert code == 1 and "ValueError: bad input" in out


def test_data_page_with_old_manifest_missing_a_column(raw_project):
    raw = raw_project / "data" / "raw" / "manifest.json"
    manifest = json.loads(raw.read_text())
    for rec in manifest.values():
        rec.pop("downloaded_at")
    raw.write_text(json.dumps(manifest))
    from bioinsight import pipeline
    assert pipeline.run_script("preprocess")[0] == 0
    at = AppTest.from_file(str(ROOT / "app_pages/data_processing.py"), default_timeout=60).run()
    assert not at.exception, at.exception


def test_home_set_up_button(raw_project):
    at = AppTest.from_file(str(ROOT / "app_pages/home.py"), default_timeout=180).run()
    assert not at.exception
    button = next(b for b in at.button if b.label == "Set up data now")
    button.click().run()
    assert not at.exception
    assert any("Every step has been run" in s.value for s in at.success)
