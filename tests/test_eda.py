"""Tests for exploratory analysis functions (SYNTHETIC data, never used as findings)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bioinsight.analysis import eda


def synthetic(n_genes=300, n_patients=10, effect=2.0, seed=0):
    """SYNTHETIC paired data: tumour samples get +effect on the first 30 genes."""
    rng = np.random.default_rng(seed)
    ids, labels, patients = [], [], []
    for p in range(1, n_patients + 1):
        for lab in ("Normal", "Tumour"):
            ids.append(f"GSM{p}{lab[0]}")
            labels.append(lab)
            patients.append(str(p))
    base = rng.normal(8, 1.5, size=(n_genes, 1))
    values = base + rng.normal(0, 0.3, size=(n_genes, len(ids)))
    tumour = np.array(labels) == "Tumour"
    values[:30, tumour] += effect
    genes = pd.DataFrame(values, index=[f"G{i}" for i in range(n_genes)], columns=ids)
    samples = pd.DataFrame({"label": labels, "patient_id": patients}, index=pd.Index(ids, name="sample_id"))
    return genes, samples


def test_class_summary():
    _, samples = synthetic()
    out = eda.class_summary(samples).set_index("label")
    assert out.loc["Tumour", "samples"] == 10 and out["share"].sum() == pytest.approx(1)


def test_sample_summary_quantiles_ordered():
    genes, samples = synthetic()
    s = eda.sample_summary(genes, samples)
    assert len(s) == 20
    assert (s["p01"] <= s["q1"]).all() and (s["q1"] <= s["median"]).all() and (s["median"] <= s["q3"]).all()
    assert (s["missing"] == 0).all()


def test_missing_summary_counts():
    genes, _ = synthetic()
    genes.iloc[0, 0] = np.nan
    genes.iloc[5, 3] = np.nan
    m = eda.missing_summary(genes)
    assert m["missing_values"] == 2 and m["genes_with_missing"] == 2 and m["samples_with_missing"] == 2


def test_histograms_share_sums_to_one_per_group():
    genes, samples = synthetic()
    h = eda.group_histograms(genes, samples, bins=40)
    assert h.groupby("label")["share"].sum().round(6).tolist() == [1.0, 1.0]


def test_top_variance_genes_ignores_labels_and_picks_variable_genes():
    genes, _ = synthetic()
    top = eda.top_variance_genes(genes, 30)
    assert set(top.index) == {f"G{i}" for i in range(30)}  # only these genes vary between groups
    with pytest.raises(ValueError):
        eda.top_variance_genes(genes, 0)


def test_pca_separates_synthetic_groups():
    genes, samples = synthetic()
    res = eda.run_pca(genes, samples, n_genes=100, n_components=5)
    pc1 = res.scores.groupby("label")["PC1"].mean()
    assert abs(pc1["Tumour"] - pc1["Normal"]) > 3
    assert res.explained.is_monotonic_decreasing and res.explained.sum() <= 1


def test_pca_components_capped_by_samples():
    genes, samples = synthetic(n_patients=2)
    res = eda.run_pca(genes, samples, n_genes=50, n_components=10)
    assert res.scores.filter(like="PC").shape[1] == 3  # 4 samples -> at most 3 components


def test_correlation_symmetric_and_clustered_by_group():
    genes, samples = synthetic()
    corr = eda.sample_correlation(genes, n_genes=100)
    assert np.allclose(corr.values, corr.values.T) and np.allclose(np.diag(corr.values), 1)
    order_labels = samples.loc[corr.index, "label"].tolist()
    changes = sum(a != b for a, b in zip(order_labels, order_labels[1:], strict=False))
    assert changes == 1  # clustering puts all of one group together


def test_outlier_detects_corrupted_sample():
    genes, samples = synthetic(n_patients=15)
    rng = np.random.default_rng(5)
    genes["GSM3N"] = rng.permutation(genes["GSM3N"].to_numpy())  # scrambled profile
    res = eda.run_pca(genes, samples, n_genes=200, n_components=5)
    table = eda.outlier_table(genes, samples, res, n_genes=200)
    assert table.loc["GSM3N", "flagged"]
    assert table["flagged"].sum() <= 2


def test_no_flags_on_clean_data():
    genes, samples = synthetic(n_patients=15, seed=3)
    res = eda.run_pca(genes, samples, n_genes=200)
    assert eda.outlier_table(genes, samples, res, n_genes=200)["flag_correlation"].sum() == 0


def test_pair_shift_one_row_per_complete_pair():
    genes, samples = synthetic()
    samples.loc["GSM1N", "patient_id"] = None
    shifts = eda.pair_shift(eda.run_pca(genes, samples, n_genes=100))
    assert len(shifts) == 9
    assert (np.sign(shifts["d_PC1"]) == np.sign(shifts["d_PC1"].iloc[0])).all()


@pytest.mark.parametrize("dtype", ["str", "category", "object"])
def test_pair_counts_any_label_dtype(dtype):
    samples = pd.DataFrame({
        "label": ["Normal", "Tumour", "Normal", "Tumour", "Tumour", "Normal"],
        "patient_id": ["1", "1", "2", "2", "3", None],
    }).astype({"label": dtype})
    assert eda.pair_counts(samples) == (3, 2)


def test_pair_counts_duplicate_tumour_not_a_pair():
    samples = pd.DataFrame({"label": ["Normal", "Tumour", "Tumour"], "patient_id": ["7", "7", "7"]})
    assert eda.pair_counts(samples) == (1, 0)
