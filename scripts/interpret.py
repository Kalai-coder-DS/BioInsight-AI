r"""Write the evidence-linked interpretation report from the processed data and saved results.

Usage (project folder):
    .\.venv\Scripts\python.exe scripts\interpret.py

Reads data/processed/ and (if present) results/ml_*.  Writes results/interpretation.md and
results/interpretation_findings.json, and prints the plain-language summary. No internet needed.
"""

from __future__ import annotations

import json
import sys

import pandas as pd

from bioinsight.analysis.interpret import build_findings, check_findings, to_markdown
from bioinsight.analysis.stats import StatsError
from bioinsight.config import ensure_directories, get_settings
from bioinsight.logging_utils import run_logged


def main() -> int:
    s = get_settings()
    ensure_directories(s)
    proc, out = s.paths["processed_data"], s.paths["results"]
    data = []
    for ds in (s.primary_dataset, s.validation_dataset):
        g, sm = proc / f"{ds.accession}_expression_genes.parquet", proc / f"{ds.accession}_samples.parquet"
        if not (g.exists() and sm.exists()):
            print(f"[FAIL] {ds.accession} is not processed. Run scripts\\preprocess.py first.")
            return 1
        data.append((pd.read_parquet(g), pd.read_parquet(sm)))
    ml = None
    if all((out / n).exists() for n in ("ml_summary.json", "ml_cv_summary.parquet", "ml_external.parquet")):
        ml = (json.loads((out / "ml_summary.json").read_text(encoding="utf-8")),
              pd.read_parquet(out / "ml_cv_summary.parquet"), pd.read_parquet(out / "ml_external.parquet"))
    else:
        print("[NOTE] No saved model results; run scripts\\train_models.py to add the model findings.")
    try:
        findings = build_findings(s.primary_dataset.accession, *data[0], s.validation_dataset.accession, *data[1],
                                  alpha=s.fdr_alpha, min_fc=s.min_abs_log2_fold_change, ml=ml)
    except StatsError as exc:
        print(f"[FAIL] {exc}")
        return 1
    problems = check_findings(findings)
    (out / "interpretation.md").write_text(to_markdown(findings), encoding="utf-8")
    (out / "interpretation_findings.json").write_text(
        json.dumps([f.to_dict() for f in findings], indent=2, default=str), encoding="utf-8")
    for f in findings:
        print(f"\n[{f.kind.upper()}] {f.title}\n  {f.text}")
    print(f"\nNumber check: {'PASSED, every figure traced to the results' if not problems else problems}")
    print(f"Saved {out / 'interpretation.md'}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(run_logged("interpret", main))
