"""Phase 10 quality checks: accessibility (colour contrast), edge cases and real-size performance.

All data here is SYNTHETIC. The performance test is marked 'slow'; run it with:  pytest -m slow
"""

from __future__ import annotations

import re
import time
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bioinsight import llm, report
from bioinsight.analysis import interpret as it
from bioinsight.ui import theme

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ accessibility (WCAG 2.x contrast)

def _lum(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def blend(fg: str, bg: str, alpha: float) -> str:
    f = [int(fg[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(bg[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(alpha * x + (1 - alpha) * y):02X}" for x, y in zip(f, b, strict=True))


def test_contrast_helper_known_values():
    assert contrast("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast("#777777", "#FFFFFF") == pytest.approx(4.48, abs=0.01)


def test_streamlit_theme_text_meets_wcag_aa():
    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
    for mode in ("light", "dark"):
        t, sb = cfg[mode], cfg[mode]["sidebar"]
        assert contrast(t["textColor"], t["backgroundColor"]) >= 4.5, mode
        assert contrast(t["textColor"], t["secondaryBackgroundColor"]) >= 4.5, mode
        assert contrast(t["primaryColor"], t["backgroundColor"]) >= 4.5, mode            # links, active tabs
        assert contrast(sb["textColor"], sb["backgroundColor"]) >= 4.5, mode
        assert contrast(sb["textColor"], sb["secondaryBackgroundColor"]) >= 4.5, mode   # selected page


def test_custom_css_meets_wcag_aa_in_both_modes():
    css = theme._CSS
    end = re.search(r"#102D2B 0%, (#[0-9A-Fa-f]{6}) 100%", css).group(1)
    assert contrast("#E8F3EF", end) >= 4.5 and contrast("#E8F3EF", "#102D2B") >= 4.5     # hero text
    alpha = float(re.search(r"background: rgba\(22,125,112,(\.\d+)\)", css).group(1))
    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
    for mode in ("light", "dark"):
        bg, text = cfg[mode]["backgroundColor"], cfg[mode]["textColor"]
        card = blend("#167D70", bg, alpha)
        assert contrast(text, card) >= 4.5, mode                         # KPI values
        assert contrast(blend(text, card, 0.75), card) >= 4.5, mode       # faded KPI label (opacity .75)
    wait = re.search(r"\.bi-status-wait \{color: (#[0-9A-Fa-f]{6})", css).group(1)
    assert contrast(wait, cfg["light"]["backgroundColor"]) >= 4.5
    assert contrast(theme.PALETTE["text_secondary"], theme.PALETTE["background"]) >= 4.5


def test_report_css_meets_wcag_aa():
    css = report._CSS
    for fg, bg in (("#566B66", "#F5F9F7"), ("#0E5A51", "#E8F3EF"), ("#18332F", "#FFF6E3"),
                   ("#E8F3EF", "#136B60"), ("#18332F", "#FFFFFF")):
        assert fg in css and contrast(fg, bg) >= 4.5, (fg, bg)


# ------------------------------------------------------------------ edge cases

def _de_summary(sig=0, up=0, down=0):
    return {"significant": sig, "higher_in_tumour": up, "lower_in_tumour": down, "genes_tested": 1000,
            "alpha": 0.05, "min_abs_log2fc": 1.0, "test": "Paired t-test", "robustness_test": "Wilcoxon",
            "robust_significant": 0}


def test_no_significant_genes_wording():
    f = it.de_finding("GSE0", _de_summary())
    assert "none passed" in f.text and it.check_findings([f]) == {}


def test_equal_up_and_down_wording():
    f = it.de_finding("GSE0", _de_summary(10, 5, 5))
    assert "Equal numbers" in f.text and it.check_findings([f]) == {}


def test_top_genes_and_candidates_when_empty():
    empty = pd.DataFrame({"significant": [False], "log2_fold_change": [0.1], "q_value": [0.9]}, index=["A"])
    assert it.top_genes_finding("GSE0", empty) is None
    cand = pd.DataFrame(columns=["is_candidate", "auc_validation"])
    f = it.candidates_finding(cand)
    assert f.evidence["candidates"] == 0 and "No gene passed" in f.text


def test_replication_with_no_shared_genes():
    f = it.replication_finding("A", "B", {"significant_in_primary": 5, "measured_in_validation": 0,
                                           "same_direction": 0, "replicated": 0,
                                           "fold_change_correlation": float("nan")})
    assert "could not" in f.text and it.check_findings([f]) == {}


@pytest.mark.parametrize("ext_auc, word",
                         [(0.97, "held up well"), (0.88, "dropped a little"), (0.6, "dropped clearly")])
def test_external_drop_wording(ext_auc, word):
    cv = pd.DataFrame({"roc_auc_mean": [0.5, 0.98], "roc_auc_std": [0, 0.01]},
                      index=["Baseline (majority class)", "Logistic regression"])
    ext = pd.DataFrame({"roc_auc": [0.5, ext_auc], "balanced_accuracy": [0.5, 0.8], "sensitivity": [1, 0.8],
                        "specificity": [0, 0.8]}, index=cv.index)
    f = next(x for x in it.ml_findings({"meta": {"n_test": 107}}, cv, ext) if x.id == "ml_external")
    assert word in f.text and it.check_findings([f]) == {}


def test_population_caveat_only_for_its_cohort():
    ids = {f.id for f in it.standard_caveats("GSE99999", "GSE10072", 33, 107)}
    assert "cav_population" not in ids


def test_report_model_tables_and_empty_tables():
    cv = pd.DataFrame({"roc_auc_mean": [0.5, 0.9], "roc_auc_std": [0.0, 0.05],
                       "balanced_accuracy_mean": [0.5, 0.85]},
                      index=["Baseline (majority class)", "Logistic regression"])
    ext = pd.DataFrame({"roc_auc": [0.5, 0.88], "balanced_accuracy": [0.5, 0.8], "sensitivity": [1.0, 0.8],
                        "specificity": [0.0, 0.8]}, index=cv.index)
    cvt, ext_t = report.models_tables(cv, ext)
    assert list(cvt["Model"]) == list(cv.index) and ext_t["AUC"].iloc[1] == pytest.approx(0.88)
    assert report.models_tables(None, None)[0].empty
    assert report._html_table(pd.DataFrame()) == "<p>No rows.</p>" and report._md_table(None) == "No rows.\n"
    assert report._fmt(float("nan")) == "–" and report._fmt(1e-9) == "1.0e-09" and report._fmt(True) == "Yes"


@pytest.mark.skipif(not llm.package_installed(), reason="optional anthropic package not installed")
def test_llm_maps_real_sdk_errors_to_friendly_messages():
    import anthropic
    httpx = pytest.importorskip("httpx2")
    req = httpx.Request("POST", "https://example.invalid")
    def status(cls, code):
        return cls("x", response=httpx.Response(code, request=req), body=None)
    types = llm._error_types()
    assert "key was not accepted" in llm._friendly(status(anthropic.AuthenticationError, 401), types)
    assert "Rate limit" in llm._friendly(status(anthropic.RateLimitError, 429), types)
    assert "HTTP 500" in llm._friendly(status(anthropic.InternalServerError, 500), types)
    assert "Could not reach" in llm._friendly(anthropic.APIConnectionError(request=req), types)


def test_llm_with_no_findings_and_disabled_paths(monkeypatch):
    assert not llm.reword([], client=object()).ok
    monkeypatch.setattr(llm, "package_installed", lambda: False)
    assert "not installed" in llm.status(True, "X")[1]
    with pytest.raises(llm.LLMUnavailable):
        llm.make_client("k")


def test_run_logged_records_success_and_crash(tmp_path):
    from bioinsight.logging_utils import run_logged
    assert run_logged("qa_ok", lambda: 0, log_dir=tmp_path) == 0
    with pytest.raises(RuntimeError):
        run_logged("qa_crash", lambda: (_ for _ in ()).throw(RuntimeError("boom")), log_dir=tmp_path)
    log = (tmp_path / "bioinsight.log").read_text(encoding="utf-8")
    assert "finished with exit code 0" in log and "crashed" in log and "RuntimeError: boom" in log


# ------------------------------------------------------------------ real-size performance

@pytest.mark.slow
def test_real_size_pipeline_fits_a_laptop():
    """GSE19804-sized SYNTHETIC data (21,655 genes x 120 samples; validation 12,548 x 107).

    Budgets are generous for an i5 laptop with 16 GB RAM: statistics + findings < 60 s, training < 300 s.
    """
    from bioinsight.analysis.ml import train_and_evaluate
    from tests.test_eda import synthetic
    pg, ps = synthetic(n_genes=21655, n_patients=60, seed=3)
    vg, vs = synthetic(n_genes=12548, n_patients=50, seed=4)
    vs = vs.drop(vs.index[(vs["label"] == "Normal").to_numpy() & (np.arange(len(vs)) % 7 == 1)])
    vg = vg[vs.index]
    t = time.perf_counter()
    findings = it.build_findings("GSE19804", pg, ps, "GSE10072", vg, vs, alpha=0.05, min_fc=1.0)
    t_find = time.perf_counter() - t
    assert it.check_findings(findings) == {} and t_find < 60
    t = time.perf_counter()
    res = train_and_evaluate(pg, ps, vg, vs, n_splits=5, repeats=3, seed=42)
    t_train = time.perf_counter() - t
    assert t_train < 300 and res.external.loc["Logistic regression", "roc_auc"] > 0.9
    print(f"\nfindings {t_find:.1f} s, training {t_train:.1f} s")


def test_windows_launchers_use_crlf_and_the_venv():
    for name in ("setup_windows.bat", "run_app.bat"):
        data = (ROOT / name).read_bytes()
        assert b"\r\n" in data and data.count(b"\n") == data.count(b"\r\n"), name
        assert b".venv\\Scripts\\python.exe" in data and b'cd /d "%~dp0"' in data
    assert b"py -3.12" in (ROOT / "setup_windows.bat").read_bytes()
    assert "*.bat text eol=crlf" in (ROOT / ".gitattributes").read_text()


def test_app_entry_point_adds_src_to_path():
    """Hosted platforms install requirements.txt only; app.py must make src/ importable itself."""
    import subprocess
    import sys
    code = (
        "import sys, re; text = open('app.py', encoding='utf-8').read(); "
        "prelude = text.split('from bioinsight')[0]; "
        "prelude = re.sub(r'^import streamlit as st$', '', prelude, flags=re.M); "
        "sys.path = [p for p in sys.path if 'src' not in p]; "
        "g = {'__file__': 'app.py'}; exec(prelude, g); "
        "import pathlib; want = pathlib.Path('app.py').resolve().parent / 'src'; "
        "assert pathlib.Path(sys.path[0]) == want, sys.path[0]"
    )
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


def test_server_is_headless_for_cloud_but_launcher_opens_browser():
    """Without headless = true, Streamlit Cloud waits for the first-run e-mail prompt and the app
    fails its health check ("Oh no. Error running app")."""
    import tomllib
    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert cfg["server"]["headless"] is True
    assert b"--server.headless false" in (ROOT / "run_app.bat").read_bytes()
