r"""Train and evaluate the tumour-vs-normal models, then save them.

Usage (project folder):
    .\.venv\Scripts\python.exe scripts\train_models.py

Trains on GSE19804 with patient-grouped cross-validation, tests once on GSE10072,
saves models to models\*.joblib and results to results\ml_*.
"""

from __future__ import annotations

import sys
import time

import pandas as pd

from bioinsight.analysis.ml import MLError, save_results, train_and_evaluate
from bioinsight.config import ensure_directories, get_settings
from bioinsight.logging_utils import run_logged


def main() -> int:
    s = get_settings()
    ensure_directories(s)
    proc = s.paths["processed_data"]
    data = {}
    for role, ds in (("train", s.primary_dataset), ("test", s.validation_dataset)):
        g, sm = proc / f"{ds.accession}_expression_genes.parquet", proc / f"{ds.accession}_samples.parquet"
        if not (g.exists() and sm.exists()):
            print(f"[FAIL] {ds.accession} is not processed. Run scripts\\preprocess.py first.")
            return 1
        data[role] = (pd.read_parquet(g), pd.read_parquet(sm))
    print("Training (about 1 minute on a laptop)...")
    t = time.time()
    try:
        res = train_and_evaluate(*data["train"], *data["test"], n_splits=s.cv_folds, seed=s.random_seed)
    except MLError as exc:
        print(f"[FAIL] {exc}")
        return 1
    paths = save_results(res, s.paths["models"], s.paths["results"])
    m = res.meta
    print(f"Done in {time.time() - t:.0f} s. Shared genes: {m['n_shared_genes']}; genes per model: {m['k_features']}")
    print(f"Training: {m['n_train']} samples from {m['n_patients']} patients ({m['cv']})")
    print(f"External test: {m['n_test']} samples ({m['n_test_tumour']} tumour)\n")
    cv = res.cv_summary
    print(f"{'Model':28} {'CV AUC':>14} {'CV bal. acc.':>14} {'External AUC':>13} {'External bal. acc.':>19}")
    for name in cv.index:
        e = res.external.loc[name]
        print(f"{name:28} {cv.loc[name, 'roc_auc_mean']:.3f} ± {cv.loc[name, 'roc_auc_std']:.3f} "
              f"{cv.loc[name, 'balanced_accuracy_mean']:.3f} ± {cv.loc[name, 'balanced_accuracy_std']:.3f} "
              f"{e['roc_auc']:>13.3f} {e['balanced_accuracy']:>19.3f}")
    sc = res.shuffled_check
    print(f"\nShuffled-label check: honest pipeline AUC {sc['honest_auc_mean']:.2f} (should be near 0.50); "
          f"leaky pipeline AUC {sc['leaky_auc_mean']:.2f}")
    print(f"Models saved: {', '.join(p.name for p in paths.values())}")
    print("\nPaste this summary into the project thread.")
    return 0


if __name__ == "__main__":
    sys.exit(run_logged("train_models", main))
