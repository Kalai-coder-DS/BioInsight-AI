"""Tests for the preprocessing pipeline (synthetic files, see conftest.py)."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from bioinsight.data.preprocess import (ValidationError, collapse_to_genes, needs_log2, process_dataset,
                                        save_outputs)
from tests.conftest import write_annotation, write_series_matrix


def test_log2_rule_detects_linear_scale():
    assert needs_log2(np.array([10.0, 200.0, 3000.0, 12000.0]))[0] is True


def test_log2_rule_leaves_logged_data():
    assert needs_log2(np.array([2.1, 5.5, 8.0, 13.9]))[0] is False


def test_collapse_max_mean_keeps_strongest_probe():
    expr = pd.DataFrame({"s1": [1.0, 5.0, 2.0], "s2": [1.0, 7.0, 2.0]}, index=["p1", "p2", "p3"])
    mapping = pd.Series({"p1": "GENEA", "p2": "GENEA", "p3": "GENEB"}, name="gene_symbol")
    genes = collapse_to_genes(expr, mapping, "max_mean")
    assert genes.loc["GENEA"].tolist() == [5.0, 7.0]
    assert genes.index.tolist() == ["GENEA", "GENEB"]


def test_end_to_end(tmp_path, dataset_info, prep_settings):
    series = write_series_matrix(tmp_path / "GSE0001_series_matrix.txt.gz")
    annot = write_annotation(tmp_path / "GPL0001.annot")
    probes, genes, samples, report = process_dataset(series, annot, dataset_info, prep_settings,
                                                     require_pairs=True)
    assert report.log2_applied is True
    assert report.samples_by_label == {"Tumour": 2, "Normal": 2}
    assert report.pairing["complete_pairs"] == 2 and report.pairing["fully_paired"]
    assert report.genes == 3 and set(genes.index) == {"RFC2", "HSPA6", "PAX8"}
    assert genes.to_numpy().max() < 20  # values are now on log2 scale
    paths = save_outputs(tmp_path / "out", report.accession, probes, genes, samples, report)
    assert pd.read_parquet(paths["genes"]).shape == genes.shape
    assert json.loads(paths["report"].read_text())["genes"] == 3


def test_labels_do_not_change_expression(tmp_path, dataset_info, prep_settings):
    """Preprocessing is unsupervised: swapping labels must not change the gene table."""
    annot = write_annotation(tmp_path / "GPL0001.annot")
    a = write_series_matrix(tmp_path / "a.txt")
    b = write_series_matrix(tmp_path / "b.txt", tissues=["tissue: adjacent normal lung", "tissue: lung tumour"] * 2)
    genes_a = process_dataset(a, annot, dataset_info, prep_settings, require_pairs=False)[1]
    genes_b = process_dataset(b, annot, dataset_info, prep_settings, require_pairs=False)[1]
    pd.testing.assert_frame_equal(genes_a, genes_b)


def test_probes_with_too_many_missing_removed(tmp_path, dataset_info, prep_settings):
    values = np.full((5, 4), 500.0)
    values[1, :2] = np.nan  # 50% missing in probe 1053_at
    series = write_series_matrix(tmp_path / "s.txt", values=values)
    report = process_dataset(series, write_annotation(tmp_path / "a.annot"), dataset_info, prep_settings,
                             require_pairs=False)[3]
    assert report.probes_removed_missing == 1
    assert report.missing_values_total == 2


def test_wrong_accession_rejected(tmp_path, dataset_info, prep_settings):
    series = write_series_matrix(tmp_path / "s.txt", accession="GSE9999")
    with pytest.raises(ValidationError, match="expected GSE0001"):
        process_dataset(series, write_annotation(tmp_path / "a.annot"), dataset_info, prep_settings,
                        require_pairs=False)


def test_single_class_rejected(tmp_path, dataset_info, prep_settings):
    series = write_series_matrix(tmp_path / "s.txt", tissues=["tissue: lung tumour"] * 4)
    with pytest.raises(ValidationError, match="No Normal samples"):
        process_dataset(series, write_annotation(tmp_path / "a.annot"), dataset_info, prep_settings,
                        require_pairs=False)


def test_identical_samples_flagged(tmp_path, dataset_info, prep_settings):
    values = np.tile(np.array([[100.0], [200.0], [300.0], [400.0], [500.0]]), (1, 4))
    values[:, 2:] *= 2
    report = process_dataset(write_series_matrix(tmp_path / "s.txt", values=values),
                             write_annotation(tmp_path / "a.annot"), dataset_info, prep_settings,
                             require_pairs=False)[3]
    assert len(report.identical_sample_pairs) == 2
    assert any("identical" in w for w in report.warnings)
