r"""Run differential expression for both datasets and save the results.

Usage (project folder):
    .\.venv\Scripts\python.exe scripts\run_statistics.py

Reads data/processed/, writes results/<accession>_differential_expression.(parquet|csv),
results/<accession>_de_summary.json and results/replication.(parquet|json).
"""

from __future__ import annotations

import json
import sys

import pandas as pd

from bioinsight.analysis.stats import StatsError, replication, run_de
from bioinsight.config import ensure_directories, get_settings
from bioinsight.logging_utils import run_logged


def main() -> int:
    s = get_settings()
    ensure_directories(s)
    proc, out = s.paths["processed_data"], s.paths["results"]
    tables = {}
    for role, ds, paired in (("primary", s.primary_dataset, True), ("validation", s.validation_dataset, False)):
        g, sm = proc / f"{ds.accession}_expression_genes.parquet", proc / f"{ds.accession}_samples.parquet"
        print(f"\n== {ds.accession} ({role}) ==")
        if not (g.exists() and sm.exists()):
            print("[FAIL] Processed data not found. Run scripts\\preprocess.py first.")
            return 1
        try:
            res = run_de(pd.read_parquet(g), pd.read_parquet(sm), paired=paired,
                         alpha=s.fdr_alpha, min_abs_log2fc=s.min_abs_log2_fold_change)
        except StatsError as exc:
            print(f"[FAIL] {exc}")
            return 1
        res.table.to_parquet(out / f"{ds.accession}_differential_expression.parquet")
        res.table.to_csv(out / f"{ds.accession}_differential_expression.csv")
        summary = res.summary()
        (out / f"{ds.accession}_de_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        tables[role] = res.table
        print(f"  Design               {summary['design']} ({summary['test']}; check: {summary['robustness_test']})")
        print(f"  Samples              Normal {summary['n_normal']}, Tumour {summary['n_tumour']}, "
              f"pairs {summary['n_pairs']}")
        print(f"  Genes tested         {summary['genes_tested']} (untestable: {summary['genes_untestable']})")
        print(f"  q < {s.fdr_alpha}             {summary['q_below_alpha_any_effect']} genes (any effect size)")
        print(f"  Significant          {summary['significant']} (q < {s.fdr_alpha} and |log2FC| >= "
              f"{s.min_abs_log2_fold_change}): {summary['higher_in_tumour']} higher, "
              f"{summary['lower_in_tumour']} lower in tumour")
        print(f"  Also significant by robustness test: {summary['robust_significant']}")
        top = res.table[res.table["significant"]].head(5)
        if len(top):
            print("  Top 5 by q-value     " + ", ".join(f"{g} ({r.log2_fold_change:+.2f})" for g, r in top.iterrows()))

    rep = replication(tables["primary"], tables["validation"], s.fdr_alpha)
    rep["detail"].to_parquet(out / "replication.parquet")
    (out / "replication.json").write_text(json.dumps({k: v for k, v in rep.items() if k != "detail"}, indent=2),
                                          encoding="utf-8")
    print("\n== Replication in the validation dataset ==")
    print(f"  {rep['significant_in_primary']} significant in {s.primary_dataset.accession}; "
          f"{rep['measured_in_validation']} also measured in {s.validation_dataset.accession}")
    print(f"  Same direction       {rep['same_direction']}")
    print(f"  Replicated (same direction, q < {s.fdr_alpha}): {rep['replicated']}")
    print(f"  Fold-change correlation r = {rep['fold_change_correlation']:.3f}")
    print("\nDone. Paste this summary into the project thread.")
    return 0


if __name__ == "__main__":
    sys.exit(run_logged("run_statistics", main))
