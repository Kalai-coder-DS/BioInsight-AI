"""Map microarray probe IDs to gene symbols using the GEO platform annotation.

Rules (documented so results are reproducible):
  * A probe annotated with exactly one gene symbol is kept.
  * A probe with no symbol, or several symbols ('A /// B'), is ambiguous and dropped,
    because its signal cannot be assigned to one gene.
  * Affymetrix control probes (IDs starting 'AFFX') are dropped when configured.
"""

from __future__ import annotations

import gzip
import io
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

SYMBOL_COLUMNS = ("Gene symbol", "Gene Symbol", "GENE_SYMBOL", "Symbol", "gene_symbol")
TABLE_BEGIN = "!platform_table_begin"
TABLE_END = "!platform_table_end"


class AnnotationError(ValueError):
    """Raised when a platform annotation file cannot be used."""


@dataclass
class ProbeMapping:
    mapping: pd.Series           # index probe_id -> gene symbol (unambiguous probes only)
    total_probes: int
    no_symbol: int
    multi_symbol: int
    symbol_column: str


def _read_lines(path: Path) -> list[str]:
    opener = gzip.open if path.suffix == ".gz" else open
    try:
        with opener(path, "rt", encoding="utf-8", errors="replace") as fh:
            return fh.readlines()
    except (OSError, EOFError) as exc:
        raise AnnotationError(f"Could not read {path.name}: {exc}") from exc


def read_platform_table(path: Path) -> pd.DataFrame:
    lines = _read_lines(Path(path))
    begin = next((i for i, line in enumerate(lines) if line.startswith(TABLE_BEGIN)), None)
    if begin is not None:
        end = next((i for i, line in enumerate(lines) if line.startswith(TABLE_END)), len(lines))
        body = lines[begin + 1:end]
    else:
        body = [line for line in lines if not line.startswith(("#", "!", "^"))]
    if not body:
        raise AnnotationError(f"{Path(path).name} contains no platform table.")
    table = pd.read_csv(io.StringIO("".join(body)), sep="\t", dtype=str, quotechar='"',
                        keep_default_na=False)
    if "ID" not in table.columns:
        raise AnnotationError(f"{Path(path).name}: platform table has no 'ID' column.")
    return table


def build_probe_mapping(table: pd.DataFrame, drop_control_probes: bool = True) -> ProbeMapping:
    symbol_col = next((c for c in SYMBOL_COLUMNS if c in table.columns), None)
    if symbol_col is None:
        raise AnnotationError(
            f"No gene symbol column found. Looked for {SYMBOL_COLUMNS}; got {list(table.columns)[:12]}.")
    df = table[["ID", symbol_col]].copy()
    df["ID"] = df["ID"].astype(str).str.strip()
    df = df[df["ID"] != ""].drop_duplicates("ID")
    if drop_control_probes:
        df = df[~df["ID"].str.startswith("AFFX")]
    symbols = df[symbol_col].fillna("").astype(str).str.strip()
    no_symbol = symbols.isin(["", "---", "-"])
    multi = symbols.str.contains("///", regex=False) & ~no_symbol
    keep = df[~no_symbol & ~multi]
    mapping = pd.Series(symbols[keep.index].values, index=keep["ID"].values, name="gene_symbol")
    mapping.index.name = "probe_id"
    return ProbeMapping(mapping=mapping, total_probes=len(df), no_symbol=int(no_symbol.sum()),
                        multi_symbol=int(multi.sum()), symbol_column=symbol_col)
