"""Shared test fixtures.

SYNTHETIC DATA NOTICE: every file built here is small, made-up test data in the GEO
file format. It exists only to test the parsing code and is never used as evidence
of any biological finding.
"""

from __future__ import annotations

import gzip
from pathlib import Path

import numpy as np
import pytest

from bioinsight.config import DatasetInfo, LabelRules, PreprocessingSettings

RULES = LabelRules(
    normal_pattern="normal|non[- ]?tumou?r|adjacent|non[- ]?involved|uninvolved",
    tumour_pattern="tumou?r|cancer|carcinoma|adenocarcinoma|nsclc",
    patient_id_pattern=r"(\d+)",
)


def write_series_matrix(path: Path, *, accession="GSE0001", platform="GPL0001", titles=None,
                        tissues=None, probes=None, values=None, truncate=False) -> Path:
    titles = titles or ["Patient 1 sample A", "Patient 1 sample B", "Patient 2 sample A", "Patient 2 sample B"]
    tissues = tissues or ["tissue: lung tumour", "tissue: adjacent normal lung"] * (len(titles) // 2)
    probes = probes or ["1007_s_at", "1053_at", "117_at", "121_at", "AFFX-BioB-5_at"]
    n = len(titles)
    gsm = [f"GSM{9000 + i}" for i in range(n)]
    if values is None:
        rng = np.random.default_rng(0)
        values = rng.uniform(50, 5000, size=(len(probes), n))  # SYNTHETIC, un-logged scale
    def q(items):
        return "\t".join(f'"{x}"' for x in items)

    lines = [
        '!Series_title\t"SYNTHETIC test series"',
        f'!Series_geo_accession\t"{accession}"',
        f'!Series_platform_id\t"{platform}"',
        f"!Sample_title\t{q(titles)}",
        f"!Sample_geo_accession\t{q(gsm)}",
        f"!Sample_source_name_ch1\t{q(['lung tissue'] * n)}",
        f"!Sample_characteristics_ch1\t{q(tissues)}",
        f"!Sample_characteristics_ch1\t{q(['gender: female'] * n)}",
        "!series_matrix_table_begin",
        q(["ID_REF", *gsm]),
    ]
    for probe, row in zip(probes, values, strict=True):
        cells = ["null" if (isinstance(v, float) and np.isnan(v)) else (v if isinstance(v, str) else f"{v:.4f}")
                 for v in row]
        lines.append(f'"{probe}"\t' + "\t".join(cells))
    if not truncate:
        lines.append("!series_matrix_table_end")
    text = "\n".join(lines) + "\n"
    if path.suffix == ".gz":
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            fh.write(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


def write_annotation(path: Path, rows=None, symbol_header="Gene symbol") -> Path:
    rows = rows or [("1007_s_at", "DDR1 /// MIR4640"), ("1053_at", "RFC2"), ("117_at", "HSPA6"),
                    ("121_at", "PAX8"), ("AFFX-BioB-5_at", "")]
    lines = ["^Annotation = GPL0001 (SYNTHETIC)", "!Annotation_date = test", "#ID = probe",
             "!platform_table_begin", f"ID\tGene title\t{symbol_header}\tGene ID"]
    lines += [f"{pid}\tsynthetic title\t{sym}\t0" for pid, sym in rows]
    lines.append("!platform_table_end")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture()
def dataset_info() -> DatasetInfo:
    return DatasetInfo(accession="GSE0001", platform="GPL0001", description="SYNTHETIC",
                       series_matrix_url="https://example.invalid/GSE0001_series_matrix.txt.gz",
                       annotation_urls=("https://example.invalid/GPL0001.annot.gz",), labels=RULES)


@pytest.fixture()
def prep_settings() -> PreprocessingSettings:
    return PreprocessingSettings(max_missing_fraction=0.2, collapse_method="max_mean", drop_control_probes=True)
