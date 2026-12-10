"""Tests for probe-to-gene mapping (synthetic annotation files)."""

from __future__ import annotations

import pytest

from bioinsight.data.annotation import AnnotationError, build_probe_mapping, read_platform_table
from tests.conftest import write_annotation


def test_ambiguous_empty_and_control_probes_dropped(tmp_path):
    pm = build_probe_mapping(read_platform_table(write_annotation(tmp_path / "a.annot")))
    assert pm.mapping.to_dict() == {"1053_at": "RFC2", "117_at": "HSPA6", "121_at": "PAX8"}
    assert pm.multi_symbol == 1          # DDR1 /// MIR4640
    assert pm.total_probes == 4          # AFFX control removed before counting
    assert pm.symbol_column == "Gene symbol"


def test_control_probes_kept_when_configured(tmp_path):
    pm = build_probe_mapping(read_platform_table(write_annotation(tmp_path / "a.annot")),
                             drop_control_probes=False)
    assert pm.total_probes == 5 and pm.no_symbol == 1


def test_soft_style_header_supported(tmp_path):
    path = write_annotation(tmp_path / "t.txt", symbol_header="Gene Symbol")
    assert build_probe_mapping(read_platform_table(path)).symbol_column == "Gene Symbol"


def test_missing_symbol_column_rejected(tmp_path):
    path = write_annotation(tmp_path / "t.txt", symbol_header="Something else")
    with pytest.raises(AnnotationError, match="No gene symbol column"):
        build_probe_mapping(read_platform_table(path))


def test_empty_file_rejected(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("#only comments\n", encoding="utf-8")
    with pytest.raises(AnnotationError):
        read_platform_table(path)
