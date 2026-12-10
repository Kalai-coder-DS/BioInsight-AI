"""Tests for the GEO series-matrix parser (synthetic files, see conftest.py)."""

from __future__ import annotations

import numpy as np
import pytest

from bioinsight.data.geo_parser import SeriesMatrixError, parse_series_matrix
from tests.conftest import write_series_matrix


@pytest.mark.parametrize("name", ["GSE0001_series_matrix.txt", "GSE0001_series_matrix.txt.gz"])
def test_parses_plain_and_gzip(tmp_path, name):
    sm = parse_series_matrix(write_series_matrix(tmp_path / name))
    assert sm.accession == "GSE0001"
    assert sm.series["platform_id"] == ["GPL0001"]
    assert sm.expression.shape == (5, 4)
    assert list(sm.samples.index) == list(sm.expression.columns)
    assert sm.expression.dtypes.unique().tolist() == [np.dtype("float64")]


def test_characteristics_become_columns(tmp_path):
    sm = parse_series_matrix(write_series_matrix(tmp_path / "s.txt"))
    assert sm.samples["char_tissue"].tolist()[:2] == ["lung tumour", "adjacent normal lung"]
    assert set(sm.samples["char_gender"]) == {"female"}
    assert "characteristics_ch1_2" in sm.samples


def test_null_and_text_values_become_missing(tmp_path):
    values = [[1.0, np.nan, 3.0, 4.0], [1.0, 2.0, "abc", 4.0]]
    sm = parse_series_matrix(write_series_matrix(tmp_path / "s.txt", probes=["a", "b"], values=values))
    assert sm.expression.isna().sum().sum() == 2
    assert any("non-numeric" in n for n in sm.notes)


def test_truncated_file_rejected(tmp_path):
    with pytest.raises(SeriesMatrixError, match="truncated"):
        parse_series_matrix(write_series_matrix(tmp_path / "s.txt", truncate=True))


def test_missing_file_rejected(tmp_path):
    with pytest.raises(SeriesMatrixError, match="not found"):
        parse_series_matrix(tmp_path / "nope.txt")


def test_non_matrix_file_rejected(tmp_path):
    bad = tmp_path / "notes.txt"
    bad.write_text("hello\nworld\n", encoding="utf-8")
    with pytest.raises(SeriesMatrixError, match="no expression table"):
        parse_series_matrix(bad)


def test_sample_count_mismatch_rejected(tmp_path):
    path = write_series_matrix(tmp_path / "s.txt")
    text = path.read_text().replace('!Sample_source_name_ch1\t"lung tissue"\t', "!Sample_source_name_ch1\t", 1)
    path.write_text(text)
    with pytest.raises(SeriesMatrixError, match="values but the table has"):
        parse_series_matrix(path)
