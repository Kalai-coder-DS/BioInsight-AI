"""Tests for the evidence-linked interpretation and the optional AI rewording (SYNTHETIC data only)."""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd
import pytest

from bioinsight import llm
from bioinsight.analysis import interpret as it
from tests.test_eda import synthetic


# ------------------------------------------------------------------ grounding check

@pytest.mark.parametrize("text", [
    "SPOCK2 changed by -2.47 (q 3.0e-22).",
    "1,176 genes were significant at q < 0.05.",
    "98% of patients agree.",
    "In GSE19804, PC1 and log2 values for HG-U133A are names, not figures.",
])
def test_grounded_text_passes(text):
    ev = {"fc": -2.4689, "q": 3.04e-22, "n": 1176, "alpha": 0.05, "share": 0.9833}
    assert it.ungrounded_numbers(text, ev) == []


@pytest.mark.parametrize("text, bad", [
    ("1,200 genes were significant.", ["1,200"]),
    ("AUC was 0.97.", ["0.97"]),
    ("About 75% agree.", ["75%"]),
    ("q = 4.0e-22", ["4.0e-22"]),
])
def test_invented_numbers_are_caught(text, bad):
    ev = {"fc": -2.4689, "q": 3.04e-22, "n": 1176, "auc": 0.9, "share": 0.9833}
    assert it.ungrounded_numbers(text, ev) == bad


def test_nested_evidence_and_bools_ignored():
    ev = {"genes": {"A": {"fc": 1.25}}, "flag": True, "missing": None, "nan": float("nan"), "list": [7, 8]}
    assert it.ungrounded_numbers("A rose 1.25; 7 and 8 too.", ev) == []
    assert it.ungrounded_numbers("1 flag", ev) == ["1"]          # True is not the number 1


# ------------------------------------------------------------------ findings on synthetic data

@pytest.fixture(scope="module")
def findings():
    pg, ps = synthetic(n_genes=300, n_patients=12)
    vg, vs = synthetic(n_genes=300, n_patients=8, seed=1)
    cv = pd.DataFrame({"roc_auc_mean": [0.5, 0.93, 0.91], "roc_auc_std": [0.0, 0.04, 0.05]},
                      index=["Baseline (majority class)", "Logistic regression", "Random forest"])
    ext = pd.DataFrame({"roc_auc": [0.5, 0.88, 0.95], "balanced_accuracy": [0.5, 0.8, 0.9],
                        "sensitivity": [1.0, 0.75, 0.9], "specificity": [0.0, 0.85, 0.9]}, index=cv.index)
    summary = {"meta": {"n_patients": 12, "k_features": 100, "n_test": 16,
                        "cv": "3 x 5-fold StratifiedGroupKFold by patient"},
               "shuffled_check": {"honest_auc_mean": 0.46, "honest_auc_std": 0.1,
                                  "leaky_auc_mean": 0.95, "leaky_auc_std": 0.03}}
    return it.build_findings("GSE19804", pg, ps, "GSE10072", vg, vs, alpha=0.05, min_fc=1.0,
                             ml=(summary, cv, ext))


def test_every_template_number_is_grounded(findings):
    assert it.check_findings(findings) == {}


def test_kinds_and_sources(findings):
    kinds = {f.kind for f in findings}
    assert kinds == set(it.KINDS)
    assert all(f.source and f.title and f.text for f in findings)
    assert len({f.id for f in findings}) == len(findings)


def test_de_numbers_match_the_analysis(findings):
    de = next(f for f in findings if f.id == "de_GSE19804")
    assert de.evidence["significant"] == de.evidence["higher_in_tumour"] + de.evidence["lower_in_tumour"]
    assert de.evidence["higher_in_tumour"] == 30 and de.evidence["lower_in_tumour"] == 0  # synthetic truth


def test_best_model_chosen_by_cv_not_external(findings):
    cv = next(f for f in findings if f.id == "ml_cv")
    ext = next(f for f in findings if f.id == "ml_external")
    assert "logistic regression" in cv.text                       # 0.93 CV beats 0.91
    assert ext.evidence["external_auc"] == pytest.approx(0.88)    # not the forest's 0.95


def test_leakage_wording_depends_on_numbers():
    cv = pd.DataFrame({"roc_auc_mean": [0.5, 0.9], "roc_auc_std": [0, 0.1]},
                      index=["Baseline (majority class)", "Logistic regression"])
    ext = pd.DataFrame({"roc_auc": [0.5, 0.9], "balanced_accuracy": [0.5, 0.9], "sensitivity": [1, 0.9],
                        "specificity": [0, 0.9]}, index=cv.index)
    bad = {"meta": {}, "shuffled_check": {"honest_auc_mean": 0.8, "honest_auc_std": 0.1,
                                          "leaky_auc_mean": 0.9, "leaky_auc_std": 0.1}}
    leak = next(f for f in it.ml_findings(bad, cv, ext) if f.id == "ml_leakage")
    assert "extra caution" in leak.text and "not produced by leakage" not in leak.text


def test_markdown_report_has_sections(findings):
    md = it.to_markdown(findings)
    for heading in ("## Findings", "## Hypotheses for follow-up", "## Caveats and limits", "not a diagnostic"):
        assert heading.lower() in md.lower()


def test_gene_summary_grounded_and_handles_missing_validation():
    row = pd.Series({"log2_fold_change": -2.4689, "q_value": 3.04e-22, "significant": True})
    g = it.gene_summary("SPOCK2", "GSE19804", row, 0.9833, "GSE10072", None)
    assert "not measured in GSE10072" in g.text and "lower" in g.text
    assert it.check_findings([g]) == {}
    vrow = pd.Series({"log2_fold_change": -1.9, "q_value": 1e-10})
    g2 = it.gene_summary("SPOCK2", "GSE19804", row, None, "GSE10072", vrow)
    assert "agrees" in g2.text and it.check_findings([g2]) == {}


# ------------------------------------------------------------------ optional LLM (fake client, no network)

class FakeClient:
    def __init__(self, text="", stop_reason="end_turn", exc=None):
        self.calls = []
        self._text, self._stop, self._exc = text, stop_reason, exc
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._exc:
            raise self._exc
        return SimpleNamespace(stop_reason=self._stop, model=kwargs["model"],
                               content=[SimpleNamespace(type="text", text=self._text)])


def _two_findings():
    return [it.Finding("a", it.FINDING, "Genes", "1,176 genes changed.", "n=1176", {"n": 1176}, "Stats"),
            it.Finding("b", it.CAVEAT, "Caveat", "Not causal.", "Observational.", {}, "About")]


def test_llm_accepts_grounded_text_and_sends_only_findings():
    client = FakeClient("**Genes** 1,176 genes changed. **Caveat** This does not show cause.")
    res = llm.reword(_two_findings(), client=client)
    assert res.ok and "1,176" in res.text
    call = client.calls[0]
    assert call["model"] == llm.DEFAULT_MODEL and call["fallbacks"] == "default"
    assert llm.FALLBACK_BETA in call["betas"] and "thinking" not in call
    assert "1176" in call["messages"][0]["content"]


def test_llm_rejects_invented_numbers():
    res = llm.reword(_two_findings(), client=FakeClient("About 1,500 genes changed in 80% of patients."))
    assert not res.ok and res.ungrounded == ["1,500", "80%"]


@pytest.mark.parametrize("stop, word", [("refusal", "declined"), ("max_tokens", "cut off")])
def test_llm_refusal_and_truncation(stop, word):
    res = llm.reword(_two_findings(), client=FakeClient("1,176", stop_reason=stop))
    assert not res.ok and word in res.message


def test_llm_errors_become_messages():
    res = llm.reword(_two_findings(), client=FakeClient(exc=RuntimeError("boom")))
    assert not res.ok and "failed" in res.message


def test_llm_status_and_key_lookup(monkeypatch):
    monkeypatch.delenv("BIOINSIGHT_LLM_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm.status(False, "BIOINSIGHT_LLM_API_KEY")[0] is False
    assert llm.find_api_key("BIOINSIGHT_LLM_API_KEY") is None
    assert llm.find_api_key("BIOINSIGHT_LLM_API_KEY", {"BIOINSIGHT_LLM_API_KEY": "from-secrets"}) == "from-secrets"
    monkeypatch.setenv("BIOINSIGHT_LLM_API_KEY", "test-value")
    assert llm.find_api_key("BIOINSIGHT_LLM_API_KEY") == "test-value"
    ready, msg = llm.status(True, "BIOINSIGHT_LLM_API_KEY")
    assert "test-value" not in msg                                 # never reveal the key
