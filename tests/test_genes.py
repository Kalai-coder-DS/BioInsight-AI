"""Tests for gene-level analysis (SYNTHETIC data with built-in effects; never used as findings)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from bioinsight.analysis import genes as ga
from bioinsight.analysis.stats import run_de
from tests.test_eda import synthetic


def test_find_genes_ranks_exact_then_prefix_then_contains():
    idx = pd.Index(["TP53", "TP53BP1", "ATP5", "EGFR"])
    assert ga.find_genes(idx, "tp53") == ["TP53", "TP53BP1"]
    assert ga.find_genes(idx, "P5") == ["ATP5", "TP53", "TP53BP1"]
    assert ga.find_genes(idx, "  ") == []


def test_gene_profile_and_missing_gene():
    genes, samples = synthetic(n_genes=20, n_patients=4)
    prof = ga.gene_profile(genes, samples, "G0")
    assert len(prof) == 8 and set(prof.columns) == {"label", "patient_id", "expression"}
    with pytest.raises(KeyError):
        ga.gene_profile(genes, samples, "NOPE")


def test_paired_consistency_high_for_built_in_effect():
    genes, samples = synthetic(n_genes=100, n_patients=20, effect=2.0)
    cons = ga.paired_consistency(genes, samples)
    assert (cons[[f"G{i}" for i in range(30)]] == 1.0).all()
    assert cons[[f"G{i}" for i in range(30, 100)]].mean() < 0.75


def test_single_gene_auc_matches_sklearn_and_is_direction_free():
    genes, samples = synthetic(n_genes=50, n_patients=15, effect=0.8)
    genes.loc["G49"] = -genes.loc["G0"]           # same signal, opposite direction
    auc = ga.single_gene_auc(genes, samples)
    y = (samples.loc[genes.columns, "label"] == "Tumour").astype(int)
    ref = roc_auc_score(y, genes.loc["G0"])
    assert auc["G0"] == pytest.approx(max(ref, 1 - ref))
    assert auc["G49"] == pytest.approx(auc["G0"])
    assert (auc >= 0.5).all()


def test_heatmap_zscores_and_needs_two_genes():
    genes, _ = synthetic(n_genes=40, n_patients=6)
    hm = ga.clustered_heatmap(genes, ["G0", "G1", "G2", "G35"], "test")
    assert hm.z.shape == (4, 12)
    assert np.allclose(hm.z.mean(axis=1), 0) and np.allclose(hm.z.std(axis=1, ddof=1), 1)
    with pytest.raises(ValueError):
        ga.clustered_heatmap(genes, ["G0", "MISSING"], "test")


def test_label_free_clustering_recovers_strong_groups():
    genes, samples = synthetic(n_genes=300, n_patients=15, effect=3.0)
    res = ga.cluster_samples(genes, samples, n_genes=50, k=2)
    assert res.adjusted_rand > 0.9 and res.crosstab.to_numpy().sum() == 30


def test_clustering_near_chance_without_signal():
    genes, samples = synthetic(n_genes=300, n_patients=15, effect=0.0, seed=4)
    assert ga.cluster_samples(genes, samples, n_genes=100, k=2).adjusted_rand < 0.3


def _candidates(replicate_effect: float, drop=()):
    pg, ps = synthetic(n_genes=200, n_patients=20, effect=2.0, seed=1)
    vg, vs = synthetic(n_genes=200, n_patients=15, effect=replicate_effect, seed=2)
    vg = vg.drop(index=list(drop))
    pde = run_de(pg, ps, paired=True, alpha=0.05, min_abs_log2fc=1.0).table
    vde = run_de(vg, vs, paired=False, alpha=0.05, min_abs_log2fc=1.0).table
    return ga.candidate_table(pde, pg, ps, vde, vg, vs, ga.CandidateCriteria())


def test_candidates_require_replication():
    table = _candidates(2.0, drop=["G0", "G1"])
    assert len(table) == 30
    assert table["is_candidate"].sum() == 28            # G0, G1 not on the validation chip
    assert not table.loc[["G0", "G1"], "is_candidate"].any()
    assert table.loc[table["is_candidate"], "auc_validation"].min() > 0.9


def test_no_candidates_when_validation_shows_nothing():
    table = _candidates(0.0)
    assert len(table) == 30 and table["is_candidate"].sum() <= 2
