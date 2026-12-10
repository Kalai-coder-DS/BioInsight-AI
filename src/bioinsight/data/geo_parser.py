"""Parse GEO series-matrix files (GSExxxx_series_matrix.txt[.gz]).

A series matrix has three parts:
  1. '!Series_...' lines: study-level information (title, summary, platform).
  2. '!Sample_...' lines: one tab-separated value per sample (title, characteristics, ...).
  3. A table between '!series_matrix_table_begin' and '!series_matrix_table_end':
     rows = probes (ID_REF), columns = samples (GSM IDs), values = expression.
"""

from __future__ import annotations

import csv
import gzip
import io
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

TABLE_BEGIN = "!series_matrix_table_begin"
TABLE_END = "!series_matrix_table_end"
MISSING_TOKENS = ["", "null", "NULL", "NA", "N/A", "nan", "NaN", "-"]


class SeriesMatrixError(ValueError):
    """Raised when a file is not a valid GEO series matrix."""


@dataclass
class SeriesMatrix:
    accession: str
    series: dict[str, list[str]]
    samples: pd.DataFrame          # one row per sample, indexed by GSM ID
    expression: pd.DataFrame       # probes x samples, float
    notes: list[str] = field(default_factory=list)


def _open_text(path: Path) -> io.TextIOBase:
    if path.suffix == ".gz":
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return path.open("r", encoding="utf-8", errors="replace")


def _split(line: str) -> list[str]:
    return next(csv.reader([line.rstrip("\n\r")], delimiter="\t", quotechar='"'))


def parse_series_matrix(path: Path) -> SeriesMatrix:
    path = Path(path)
    if not path.exists():
        raise SeriesMatrixError(f"File not found: {path}")

    series: dict[str, list[str]] = defaultdict(list)
    sample_rows: list[tuple[str, list[str]]] = []
    table_lines: list[str] = []
    in_table = False
    saw_end = False

    try:
        with _open_text(path) as fh:
            for line in fh:
                if in_table:
                    if line.startswith(TABLE_END):
                        saw_end = True
                        in_table = False
                        continue
                    table_lines.append(line)
                elif line.startswith(TABLE_BEGIN):
                    in_table = True
                elif line.startswith("!Series_"):
                    key, *values = _split(line)
                    series[key[len("!Series_"):]].extend(v for v in values if v != "")
                elif line.startswith("!Sample_"):
                    key, *values = _split(line)
                    sample_rows.append((key[len("!Sample_"):], values))
    except (OSError, gzip.BadGzipFile, EOFError) as exc:
        raise SeriesMatrixError(f"Could not read {path.name}: {exc}") from exc

    if not table_lines:
        raise SeriesMatrixError(f"{path.name} has no expression table; is it a GEO series matrix?")
    if not saw_end:
        raise SeriesMatrixError(f"{path.name} is truncated: '{TABLE_END}' not found. Re-download it.")

    expression = pd.read_csv(io.StringIO("".join(table_lines)), sep="\t", quotechar='"',
                             na_values=MISSING_TOKENS, keep_default_na=False, dtype=str)
    if expression.columns[0] != "ID_REF":
        raise SeriesMatrixError(f"Expected first column 'ID_REF', found '{expression.columns[0]}'.")
    expression = expression.set_index("ID_REF")
    expression.index = expression.index.astype(str)
    expression.index.name = "probe_id"
    notes: list[str] = []
    numeric = expression.apply(pd.to_numeric, errors="coerce")
    bad = int((numeric.isna() & expression.notna()).sum().sum())
    if bad:
        notes.append(f"{bad} non-numeric expression values were treated as missing.")
    expression = numeric.astype(np.float64)

    samples = _build_sample_table(sample_rows, list(expression.columns))
    accession = (series.get("geo_accession") or [path.name.split("_")[0]])[0]
    return SeriesMatrix(accession=accession, series=dict(series), samples=samples,
                        expression=expression, notes=notes)


def _build_sample_table(rows: list[tuple[str, list[str]]], columns: list[str]) -> pd.DataFrame:
    n = len(columns)
    data: dict[str, list[str]] = {}
    counts: dict[str, int] = defaultdict(int)
    for key, values in rows:
        if len(values) != n:
            raise SeriesMatrixError(
                f"!Sample_{key} has {len(values)} values but the table has {n} samples.")
        counts[key] += 1
        name = key if counts[key] == 1 else f"{key}_{counts[key]}"
        data[name] = values
    table = pd.DataFrame(data)
    if "geo_accession" not in table:
        raise SeriesMatrixError("Missing !Sample_geo_accession line.")
    if list(table["geo_accession"]) != columns:
        raise SeriesMatrixError("Sample IDs in the header do not match the expression table columns.")
    table = table.set_index("geo_accession")
    table.index.name = "sample_id"

    # Turn 'characteristics_ch1' cells like 'tissue: normal lung' into a 'tissue' column.
    char_cols = [c for c in table.columns if c.startswith("characteristics_ch1")]
    for col in char_cols:
        for sample_id, cell in table[col].items():
            if ":" in cell:
                k, v = cell.split(":", 1)
                key = "char_" + "_".join(k.strip().lower().split())
                table.loc[sample_id, key] = v.strip()
    return table
