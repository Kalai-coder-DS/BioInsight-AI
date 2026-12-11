"""Tests for differential expression. SYNTHETIC data only, with effects built in on purpose."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from statsmodels.stats.multitest import multipletests

from bioinsight.analysis.stats import (
    DOWN,
    NS,
    UP,
    StatsError,
    bh_qvalues,
    complete_pairs,
    paired_de,
    replication,
    run_de,
    unpaired_de,
)
from tests.test_eda import synthetic


def test_bh_matches_statsmodels():
    p = np.random.default_rng(1).uniform(size=500) ** 3
    assert np.allclose(bh_qvalues(p), multipletests(p, method="fdr_bh")[1])


def test_bh_keeps_nan_out_of_correction():
    q = bh_qvalues(np.array([0.01, np.nan, 0.04]))
    assert np.isnan(q[1]) and np.allclose(q[[0, 2]], multipletests([0.01, 0.04], method="fdr_bh")[1])


def test_complete_pairs_skips_incomplete_and_duplicates():
    s = pd.DataFrame({"label": ["Normal", "Tumour", "Tumour", "Normal", "Tumour", "Tumour"],
                      "patient_id": ["1", "1", "2", "3", "3", "3"]},
                     index=pd.Index([f"S{i}" for i in range(6)], name="sample_id"))
    pairs = complete_pairs(s)
    assert list(pairs.index) == ["1"] and pairs.loc["1"].tolist() == ["S0", "S1"]


def test_paired_matches_scipy_gene_by_gene():
    genes, samples = synthetic(n_genes=60, n_patients=12)
    res = paired_de(genes, samples, alpha=0.05, min_abs_log2fc=1.0)
    pairs = complete_pairs(samples)
    for gene in ["G0", "G7", "G45"]:
        t = genes.loc[gene, pairs["tumour"]].to_numpy()
        n = genes.loc[gene, pairs["normal"]].to_numpy()
        row = res.table.loc[gene]
        assert row["p_value"] == pytest.approx(stats.ttest_rel(t, n).pvalue, rel=1e-10)
        assert row["robust_p_value"] == pytest.approx(stats.wilcoxon(t - n).pvalue, rel=1e-10)
        assert row["log2_fold_change"] == pytest.approx(np.mean(t - n))
        assert row["effect_size"] == pytest.approx(np.mean(t - n) / np.std(t - n, ddof=1))
        assert row["ci95_low"] < row["log2_fold_change"] < row["ci95_high"]


def test_unpaired_matches_scipy_welch():
    genes, samples = synthetic(n_genes=40, n_patients=10)
    samples = samples.drop(index=["GSM1N", "GSM2N"])
    genes = genes[samples.index]
    res = unpaired_de(genes, samples, alpha=0.05, min_abs_log2fc=1.0)
    t_ids, n_ids = samples.index[samples.label == "Tumour"], samples.index[samples.label == "Normal"]
    a, b = genes.loc["G3", t_ids], genes.loc["G3", n_ids]
    row = res.table.loc["G3"]
    assert row["p_value"] == pytest.approx(stats.ttest_ind(a, b, equal_var=False).pvalue, rel=1e-10)
    assert row["robust_p_value"] == pytest.approx(stats.mannwhitneyu(a, b).pvalue, rel=1e-10)
    assert res.n_normal == 8 and res.n_tumour == 10


def test_finds_built_in_effect_and_nothing_else():
    genes, samples = synthetic(n_genes=500, n_patients=20, effect=2.0)  # G0..G29 are +2 in tumour
    res = run_de(genes, samples, paired=True, alpha=0.05, min_abs_log2fc=1.0)
    found = set(res.table.index[res.table["call"] == UP])
    assert found == {f"G{i}" for i in range(30)}
    assert (res.table["call"] == DOWN).sum() == 0


def test_null_data_gives_few_false_positives():
    genes, samples = synthetic(n_genes=2000, n_patients=15, effect=0.0, seed=7)
    res = run_de(genes, samples, paired=True, alpha=0.05, min_abs_log2fc=0.0)
    assert (res.table["q_value"] < 0.05).sum() <= 5
    assert 0.03 < (res.table["p_value"] < 0.05).mean() < 0.07  # about 5% by chance


def test_fold_change_threshold_applied():
    genes, samples = synthetic(n_genes=200, n_patients=20, effect=0.6)
    loose = run_de(genes, samples, paired=True, alpha=0.05, min_abs_log2fc=0.0).summary()
    strict = run_de(genes, samples, paired=True, alpha=0.05, min_abs_log2fc=1.0).summary()
    assert loose["significant"] >= 25 and strict["significant"] == 0


def test_constant_gene_is_untestable_not_significant():
    genes, samples = synthetic(n_genes=50, n_patients=8)
    genes.loc["G49"] = 5.0
    res = run_de(genes, samples, paired=True, alpha=0.05, min_abs_log2fc=1.0)
    assert res.genes_untestable == 1 and np.isnan(res.table.loc["G49", "p_value"])
    assert res.table.loc["G49", "call"] == NS


def test_too_few_pairs_raises():
    genes, samples = synthetic(n_genes=20, n_patients=2)
    with pytest.raises(StatsError, match="pairs"):
        run_de(genes, samples, paired=True, alpha=0.05, min_abs_log2fc=1.0)


def test_invalid_alpha_raises():
    genes, samples = synthetic(n_genes=20, n_patients=5)
    with pytest.raises(StatsError):
        run_de(genes, samples, paired=True, alpha=1.5, min_abs_log2fc=1.0)


def test_replication_counts():
    g1, s1 = synthetic(n_genes=300, n_patients=20, effect=2.0, seed=1)
    g2, s2 = synthetic(n_genes=300, n_patients=15, effect=2.0, seed=2)
    g2 = g2.drop(index=["G0", "G1"])                       # not on the validation chip
    p = run_de(g1, s1, paired=True, alpha=0.05, min_abs_log2fc=1.0).table
    v = run_de(g2, s2, paired=False, alpha=0.05, min_abs_log2fc=1.0).table
    rep = replication(p, v, 0.05)
    assert rep["significant_in_primary"] == 30 and rep["measured_in_validation"] == 28
    assert rep["replicated"] == 28 and rep["same_direction"] == 28
