r"""Turn downloaded GEO files into clean, validated tables.

Usage (project folder, venv active, after download_data.py):
    python scripts/preprocess.py
    python scripts/preprocess.py --dataset primary

Writes Parquet tables and <accession>_qc_report.json to data/processed/ and prints a
summary. Paste that summary back to the project thread so the counts can be checked.
"""

from __future__ import annotations

import argparse
import sys

from bioinsight.config import dataset_by_key, ensure_directories, get_settings
from bioinsight.data.annotation import AnnotationError
from bioinsight.data.download import load_manifest
from bioinsight.data.geo_parser import SeriesMatrixError
from bioinsight.data.labels import LabelError
from bioinsight.data.preprocess import QCReport, ValidationError, process_dataset, save_outputs
from bioinsight.logging_utils import run_logged


def _raw_file(manifest: dict, accession: str, kind: str):
    for name, rec in manifest.items():
        if rec["accession"] == accession and rec["kind"] == kind:
            return name
    return None


def print_report(r: QCReport) -> None:
    p = r.pairing
    print(f"  Samples              {r.samples_total}  {r.samples_by_label}")
    print(f"  Probes in matrix     {r.probes_in_matrix}  (duplicate IDs: {r.duplicate_probe_ids})")
    print(f"  Value range (raw)    {r.value_range_before[0]:.3g} to {r.value_range_before[1]:.3g}")
    print(f"  log2 applied         {r.log2_applied}")
    print(f"  Missing values       {r.missing_values_total} total; probes removed: {r.probes_removed_missing}")
    print(f"  Annotation           column '{r.annotation_symbol_column}', {r.annotation_probes} probes, "
          f"{r.annotation_no_symbol} without symbol, {r.annotation_multi_symbol} multi-gene")
    print(f"  Probes mapped        {r.probes_mapped}")
    print(f"  Genes after collapse {r.genes}  (method: {r.collapse_method})")
    print(f"  Patients / pairs     {p['patients']} / {p['complete_pairs']} complete "
          f"(tumour-only {p['tumour_only']}, normal-only {p['normal_only']})")
    for note in r.notes:
        print(f"  [NOTE] {note}")
    for warning in r.warnings:
        print(f"  [WARN] {warning}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", choices=["primary", "validation", "all"], default="all")
    args = parser.parse_args(argv)

    settings = get_settings()
    ensure_directories(settings)
    raw_dir, out_dir = settings.paths["raw_data"], settings.paths["processed_data"]
    manifest = load_manifest(raw_dir)
    keys = ["primary", "validation"] if args.dataset == "all" else [args.dataset]

    failures = 0
    for key in keys:
        ds = dataset_by_key(settings, key)
        print(f"\n== {ds.accession} ({key}) ==")
        series = _raw_file(manifest, ds.accession, "series_matrix")
        annot = _raw_file(manifest, ds.platform, "annotation")
        if not series or not annot:
            print("[FAIL] Raw files not found. Run: python scripts/download_data.py")
            failures += 1
            continue
        try:
            probes, genes, samples, report = process_dataset(
                raw_dir / series, raw_dir / annot, ds, settings.preprocessing,
                require_pairs=(key == "primary"))
        except (SeriesMatrixError, AnnotationError, LabelError, ValidationError) as exc:
            print(f"[FAIL] {exc}")
            failures += 1
            continue
        paths = save_outputs(out_dir, ds.accession, probes, genes, samples, report)
        print_report(report)
        print(f"[ OK ] Saved {', '.join(p.name for p in paths.values())}")

    if failures:
        print("\nPreprocessing did not finish for every dataset. Copy the messages above into the project thread.")
        return 1
    print("\nDone. Copy the summary above into the project thread so the counts can be verified.")
    return 0


if __name__ == "__main__":
    sys.exit(run_logged("preprocess", main))
