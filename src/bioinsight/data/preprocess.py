"""Reproducible preprocessing: series matrix -> clean gene-level expression table.

Steps (all unsupervised, so no class label is used to change the data, which keeps
later statistics and machine learning free from label leakage):
  1. Parse the series matrix and platform annotation.
  2. Check duplicates (probe IDs, sample IDs, identical sample columns).
  3. Detect whether values are already log2; apply log2 only if they are not.
  4. Remove probes missing in too many samples (no imputation here; imputation, if
     ever needed, happens inside model training folds).
  5. Map probes to gene symbols; drop control and ambiguous probes.
  6. Collapse several probes per gene to one row.
  7. Label samples Tumour/Normal and check patient pairing.
  8. Save Parquet tables and a JSON quality report.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from bioinsight.config import DatasetInfo, PreprocessingSettings
from bioinsight.data.annotation import ProbeMapping, build_probe_mapping, read_platform_table
from bioinsight.data.geo_parser import SeriesMatrix, parse_series_matrix
from bioinsight.data.labels import NORMAL, TUMOUR, assign_labels, summarise_pairing


class ValidationError(ValueError):
    """Raised when processed data fails a hard quality rule."""


@dataclass
class QCReport:
    accession: str
    platform_declared: list[str]
    created_at: str
    samples_total: int
    samples_by_label: dict[str, int]
    probes_in_matrix: int
    duplicate_probe_ids: int
    identical_sample_pairs: list[list[str]]
    value_range_before: list[float]
    log2_applied: bool
    log2_rule: str
    nonpositive_values_set_missing: int
    missing_values_total: int
    missing_values_by_sample_max: int
    probes_removed_missing: int
    annotation_symbol_column: str
    annotation_probes: int
    annotation_no_symbol: int
    annotation_multi_symbol: int
    probes_mapped: int
    genes: int
    collapse_method: str
    pairing: dict
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def needs_log2(values: np.ndarray) -> tuple[bool, str]:
    """GEO2R's rule for detecting un-logged data (same rule NCBI uses in GEO2R)."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        raise ValidationError("Expression table contains no numeric values.")
    qx = np.quantile(finite, [0.0, 0.25, 0.5, 0.75, 0.99, 1.0])
    apply = bool(qx[4] > 100 or (qx[5] - qx[0] > 50 and qx[1] > 0))
    rule = (f"quantiles 0/25/50/75/99/100% = {', '.join(f'{q:.3g}' for q in qx)}; "
            "log2 applied if 99th percentile > 100, or range > 50 with 25th percentile > 0")
    return apply, rule


def identical_sample_pairs(expr: pd.DataFrame) -> list[list[str]]:
    hashes = pd.util.hash_pandas_object(expr.T.fillna(-1e300), index=False)
    dup = hashes[hashes.duplicated(keep=False)]
    groups = dup.groupby(dup.values).groups
    return [sorted(map(str, idx)) for idx in groups.values()]


def collapse_to_genes(expr: pd.DataFrame, mapping: pd.Series, method: str) -> pd.DataFrame:
    mapped = expr.join(mapping, how="inner")
    if method == "max_mean":
        mean = mapped.drop(columns="gene_symbol").mean(axis=1, skipna=True)
        best = mean.groupby(mapped["gene_symbol"]).idxmax()
        genes = mapped.loc[best.values].set_index("gene_symbol")
    elif method == "mean":
        genes = mapped.groupby("gene_symbol").mean()
    else:
        raise ValueError(f"Unknown collapse method '{method}'.")
    genes.index.name = "gene_symbol"
    return genes.sort_index()


def process_dataset(series_path: Path, annotation_path: Path, dataset: DatasetInfo,
                    prep: PreprocessingSettings, *, require_pairs: bool) -> tuple[
                        pd.DataFrame, pd.DataFrame, pd.DataFrame, QCReport]:
    """Run every step and return (probe table, gene table, sample table, report)."""
    sm: SeriesMatrix = parse_series_matrix(series_path)
    warnings: list[str] = []
    notes = list(sm.notes)

    if sm.accession != dataset.accession:
        raise ValidationError(f"File is {sm.accession}, expected {dataset.accession}.")
    platforms = sm.series.get("platform_id", [])
    if platforms and dataset.platform not in platforms:
        raise ValidationError(f"Series platform {platforms} does not include {dataset.platform}.")

    expr = sm.expression
    if expr.columns.duplicated().any():
        raise ValidationError("Duplicate sample IDs in the expression table.")
    dup_probes = int(expr.index.duplicated().sum())
    if dup_probes:
        warnings.append(f"{dup_probes} duplicate probe IDs found; the first occurrence was kept.")
        expr = expr[~expr.index.duplicated(keep="first")]
    identical = identical_sample_pairs(expr)
    if identical:
        warnings.append(f"Samples with identical values (possible duplicates): {identical}")

    values = expr.to_numpy()
    value_range = [float(np.nanmin(values)), float(np.nanmax(values))]
    apply_log, rule = needs_log2(values)
    nonpositive = 0
    if apply_log:
        nonpositive = int((expr <= 0).sum().sum())
        expr = np.log2(expr.where(expr > 0))
        if nonpositive:
            notes.append(f"{nonpositive} values <= 0 cannot be log-transformed and were set to missing.")

    missing_total = int(expr.isna().sum().sum())
    missing_by_sample_max = int(expr.isna().sum().max())
    keep = expr.isna().mean(axis=1) <= prep.max_missing_fraction
    removed_missing = int((~keep).sum())
    expr = expr[keep]

    table = read_platform_table(annotation_path)
    pm: ProbeMapping = build_probe_mapping(table, drop_control_probes=prep.drop_control_probes)
    mapped_probes = expr.index.intersection(pm.mapping.index)
    if len(mapped_probes) == 0:
        raise ValidationError("No probe IDs in the series matrix match the platform annotation.")
    genes = collapse_to_genes(expr, pm.mapping, prep.collapse_method)

    samples = assign_labels(sm.samples, dataset.labels)
    by_label = samples["label"].value_counts().to_dict()
    for label in (TUMOUR, NORMAL):
        if by_label.get(label, 0) == 0:
            raise ValidationError(f"No {label} samples found; check the label patterns in config.yaml.")
    pairing = summarise_pairing(samples)
    if require_pairs and not pairing.fully_paired:
        warnings.append(
            f"Pairing incomplete: {pairing.complete_pairs} complete pairs, {pairing.tumour_only} tumour-only, "
            f"{pairing.normal_only} normal-only, conflicts for patients {pairing.conflicts[:10]}. "
            "Check patient_id_pattern in config.yaml before paired statistics (Phase 5).")

    report = QCReport(
        accession=sm.accession,
        platform_declared=platforms,
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        samples_total=int(len(samples)),
        samples_by_label={k: int(v) for k, v in by_label.items()},
        probes_in_matrix=int(len(sm.expression)),
        duplicate_probe_ids=dup_probes,
        identical_sample_pairs=identical,
        value_range_before=value_range,
        log2_applied=apply_log,
        log2_rule=rule,
        nonpositive_values_set_missing=nonpositive,
        missing_values_total=missing_total,
        missing_values_by_sample_max=missing_by_sample_max,
        probes_removed_missing=removed_missing,
        annotation_symbol_column=pm.symbol_column,
        annotation_probes=pm.total_probes,
        annotation_no_symbol=pm.no_symbol,
        annotation_multi_symbol=pm.multi_symbol,
        probes_mapped=int(len(mapped_probes)),
        genes=int(len(genes)),
        collapse_method=prep.collapse_method,
        pairing=asdict(pairing) | {"fully_paired": pairing.fully_paired},
        notes=notes,
        warnings=warnings,
    )
    return expr, genes, samples, report


def save_outputs(out_dir: Path, accession: str, probes: pd.DataFrame, genes: pd.DataFrame,
                 samples: pd.DataFrame, report: QCReport) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "probes": out_dir / f"{accession}_expression_probes.parquet",
        "genes": out_dir / f"{accession}_expression_genes.parquet",
        "samples": out_dir / f"{accession}_samples.parquet",
        "report": out_dir / f"{accession}_qc_report.json",
    }
    probes.to_parquet(paths["probes"])
    genes.to_parquet(paths["genes"])
    samples.astype({c: "string" for c in samples.columns}).to_parquet(paths["samples"])
    paths["report"].write_text(json.dumps(asdict(report), indent=2), encoding="utf-8")
    return paths


def load_report(out_dir: Path, accession: str) -> dict | None:
    path = out_dir / f"{accession}_qc_report.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
