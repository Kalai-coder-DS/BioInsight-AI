"""Machine learning: can gene expression tell tumour from normal tissue in NEW patients?

Leakage safeguards (each one is tested):
  1. Cross-platform features: only genes measured in BOTH datasets are used. Every sample is
     rank-transformed on its own (within-sample percentiles), then each gene is standardised
     within its own dataset (label-free). This aligns the two chips. It cannot leak into
     cross-validation: a per-gene shift and scale changes nothing for SelectKBest, for the
     StandardScaler-based linear models, or for random forests (a test checks this).
  2. Gene selection (SelectKBest) and scaling (StandardScaler) live INSIDE the scikit-learn
     Pipeline, so they are re-fitted on the training part of every fold only.
  3. Cross-validation splits by patient (StratifiedGroupKFold): a patient's tumour and normal
     samples are always on the same side, so the model cannot recognise the person.
  4. The external dataset (GSE10072) is used exactly once, after all choices are fixed.
  5. A shuffled-label check: with random labels the honest pipeline must score near AUC 0.5.
"""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

from bioinsight.data.labels import TUMOUR

POSITIVE = TUMOUR
MODEL_NAMES = ["Baseline (majority class)", "Logistic regression", "Linear SVM", "Random forest"]


class MLError(ValueError):
    """Raised when the data cannot support model training or evaluation."""


def rank_transform(genes: pd.DataFrame) -> pd.DataFrame:
    """Each sample (column) independently becomes within-sample percentiles in (0, 1]."""
    return genes.rank(axis=0, pct=True)


def study_standardise(x: pd.DataFrame) -> pd.DataFrame:
    """Per-gene z-score within one dataset (samples x genes). Uses no labels."""
    sd = x.std(axis=0, ddof=1).replace(0, 1.0)
    return (x - x.mean(axis=0)) / sd


def build_xy(genes: pd.DataFrame, samples: pd.DataFrame,
             features: list[str]) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    missing = [f for f in features if f not in genes.index]
    if missing:
        raise MLError(f"{len(missing)} model genes are missing from this dataset, e.g. {missing[:5]}.")
    x = study_standardise(rank_transform(genes.loc[features]).T)    # samples x genes
    s = samples.loc[x.index]
    y = (s["label"] == POSITIVE).astype(int).to_numpy()
    groups = s["patient_id"].fillna(pd.Series(s.index, index=s.index)).astype(str).to_numpy()
    return x, y, groups


def make_models(k_features: int, seed: int) -> dict[str, Pipeline]:
    def pipe(model, select=True):
        steps = []
        if select:
            steps.append(("select", SelectKBest(f_classif, k=k_features)))
        steps += [("scale", StandardScaler()), ("model", model)]
        return Pipeline(steps)
    return {
        "Baseline (majority class)": Pipeline([("model", DummyClassifier(strategy="prior"))]),
        "Logistic regression": pipe(LogisticRegression(C=0.1, max_iter=5000, random_state=seed)),
        "Linear SVM": pipe(LinearSVC(C=0.01, max_iter=20000, random_state=seed)),
        "Random forest": pipe(RandomForestClassifier(n_estimators=300, min_samples_leaf=2, n_jobs=-1,
                                                     random_state=seed)),
    }


def scores(model: Pipeline, x) -> np.ndarray:
    """Continuous score for ROC AUC: probability if available, otherwise the decision value."""
    if hasattr(model, "predict_proba"):
        return model.predict_proba(x)[:, 1]
    return model.decision_function(x)


def metrics(y: np.ndarray, pred: np.ndarray, score: np.ndarray) -> dict[str, float]:
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    auc = roc_auc_score(y, score) if len(np.unique(y)) == 2 else float("nan")
    return {
        "roc_auc": float(auc),
        "accuracy": float(accuracy_score(y, pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "sensitivity": float(tp / (tp + fn)) if tp + fn else float("nan"),
        "specificity": float(tn / (tn + fp)) if tn + fp else float("nan"),
        "f1": float(f1_score(y, pred, zero_division=0)),
    }


def grouped_cv(models: dict[str, Pipeline], x: pd.DataFrame, y: np.ndarray, groups: np.ndarray,
               n_splits: int, repeats: int, seed: int) -> tuple[pd.DataFrame, pd.Series]:
    """Repeated patient-grouped stratified CV. Returns per-fold metrics and gene selection counts."""
    rows, selected = [], pd.Series(0, index=x.columns, dtype=int)
    for r in range(repeats):
        cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed + r)
        for fold, (tr, te) in enumerate(cv.split(x, y, groups)):
            if set(groups[tr]) & set(groups[te]):
                raise MLError("A patient appears in both training and test folds.")  # defensive
            for name, template in models.items():
                m = clone(template).fit(x.iloc[tr], y[tr])
                rows.append({"model": name, "repeat": r, "fold": fold,
                             **metrics(y[te], m.predict(x.iloc[te]), scores(m, x.iloc[te]))})
                if name == "Logistic regression" and "select" in m.named_steps:
                    selected[x.columns[m.named_steps["select"].get_support()]] += 1
    return pd.DataFrame(rows), selected


def summarise_cv(folds: pd.DataFrame) -> pd.DataFrame:
    cols = ["roc_auc", "accuracy", "balanced_accuracy", "sensitivity", "specificity", "f1"]
    agg = folds.groupby("model")[cols].agg(["mean", "std"])
    agg.columns = [f"{m}_{s}" for m, s in agg.columns]
    return agg.reindex([m for m in MODEL_NAMES if m in agg.index])


def shuffled_label_check(x: pd.DataFrame, y: np.ndarray, groups: np.ndarray, k_features: int,
                         seed: int, n_splits: int = 5, n_permutations: int = 3) -> dict[str, float]:
    """Same CV with labels shuffled between patients. Honest pipeline -> about 0.5.

    For teaching, the same shuffled labels are also run with the classic mistake: selecting genes
    on ALL samples before cross-validation. That leaky version scores well above 0.5 on pure noise.
    """
    rng = np.random.default_rng(seed)
    honest = make_models(k_features, seed)["Logistic regression"]
    leaky = Pipeline([("scale", StandardScaler()), ("model", LogisticRegression(C=0.1, max_iter=5000))])
    honest_auc, leaky_auc = [], []
    for perm in range(n_permutations):
        y_rand = rng.permutation(y)  # labels carry no information at all
        leaky_genes = x.columns[SelectKBest(f_classif, k=min(k_features, x.shape[1])).fit(x, y_rand).get_support()]
        cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed + perm)
        for tr, te in cv.split(x, y_rand, groups):
            if len(np.unique(y_rand[te])) < 2:
                continue
            m = clone(honest).fit(x.iloc[tr], y_rand[tr])
            honest_auc.append(roc_auc_score(y_rand[te], scores(m, x.iloc[te])))
            lm = clone(leaky).fit(x.iloc[tr][leaky_genes], y_rand[tr])
            leaky_auc.append(roc_auc_score(y_rand[te], scores(lm, x.iloc[te][leaky_genes])))
    return {"honest_auc_mean": float(np.mean(honest_auc)), "honest_auc_std": float(np.std(honest_auc)),
            "leaky_auc_mean": float(np.mean(leaky_auc)), "leaky_auc_std": float(np.std(leaky_auc))}


def top_features(model: Pipeline, columns: pd.Index, n: int = 20) -> pd.DataFrame:
    """Genes the fitted model leans on most. Signs exist only for linear models."""
    selected = columns[model.named_steps["select"].get_support()] if "select" in model.named_steps else columns
    est = model.named_steps["model"]
    if hasattr(est, "coef_"):
        w = est.coef_.ravel()
        out = pd.DataFrame({"weight": w, "importance": np.abs(w),
                            "direction": np.where(w > 0, "pushes towards tumour", "pushes towards normal")},
                           index=selected)
    elif hasattr(est, "feature_importances_"):
        out = pd.DataFrame({"importance": est.feature_importances_}, index=selected)
    else:
        return pd.DataFrame()
    out.index.name = "gene_symbol"
    return out.sort_values("importance", ascending=False).head(n)


@dataclass
class TrainingResult:
    features: list[str]
    cv_folds: pd.DataFrame
    cv_summary: pd.DataFrame
    selection_frequency: pd.Series
    shuffled_check: dict
    external: pd.DataFrame                # model x metrics on the validation dataset
    roc_points: pd.DataFrame              # model, fpr, tpr (external)
    confusion: dict                       # model -> [[tn, fp], [fn, tp]] (external)
    importances: dict                     # model -> DataFrame
    fitted: dict = field(repr=False)      # model name -> fitted Pipeline
    meta: dict = field(default_factory=dict)


def train_and_evaluate(train_genes: pd.DataFrame, train_samples: pd.DataFrame, test_genes: pd.DataFrame,
                       test_samples: pd.DataFrame, *, k_features: int = 100, n_splits: int = 5,
                       repeats: int = 3, seed: int = 42) -> TrainingResult:
    features = sorted(set(train_genes.index) & set(test_genes.index))
    # Drop genes whose within-sample rank never varies in a dataset (for example the most highly
    # expressed gene ranks first in every sample). Label-free; such genes carry no information.
    varies = (rank_transform(train_genes.loc[features]).std(axis=1) > 0) & \
             (rank_transform(test_genes.loc[features]).std(axis=1) > 0)
    features = list(varies.index[varies])
    if len(features) < k_features:
        raise MLError(f"Only {len(features)} genes are shared by both datasets; need at least {k_features}.")
    x, y, groups = build_xy(train_genes, train_samples, features)
    if min(y.sum(), len(y) - y.sum()) < n_splits:
        raise MLError("Too few samples in one class for this many folds.")
    models = make_models(k_features, seed)
    folds, selected = grouped_cv(models, x, y, groups, n_splits, repeats, seed)
    shuffled = shuffled_label_check(x, y, groups, k_features, seed, n_splits)

    xt, yt, _ = build_xy(test_genes, test_samples, features)
    ext_rows, roc_rows, conf, imps, fitted = [], [], {}, {}, {}
    for name, template in models.items():
        m = clone(template).fit(x, y)                       # final model: all training data
        fitted[name] = m
        sc, pred = scores(m, xt), m.predict(xt)
        ext_rows.append({"model": name, **metrics(yt, pred, sc)})
        fpr, tpr, _ = roc_curve(yt, sc)
        roc_rows.append(pd.DataFrame({"model": name, "fpr": fpr, "tpr": tpr}))
        conf[name] = confusion_matrix(yt, pred, labels=[0, 1]).tolist()
        if name != "Baseline (majority class)":
            imps[name] = top_features(m, x.columns)
    meta = {
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "n_train": int(len(y)), "n_train_tumour": int(y.sum()), "n_patients": int(len(set(groups))),
        "n_test": int(len(yt)), "n_test_tumour": int(yt.sum()),
        "n_shared_genes": len(features), "k_features": k_features, "cv": f"{repeats} x {n_splits}-fold "
        "StratifiedGroupKFold by patient", "seed": seed, "sklearn": sklearn.__version__,
        "python": platform.python_version(),
    }
    return TrainingResult(features, folds, summarise_cv(folds), selected.sort_values(ascending=False),
                          shuffled, pd.DataFrame(ext_rows).set_index("model"),
                          pd.concat(roc_rows, ignore_index=True), conf, imps, fitted, meta)


# ------------------------------------------------------------------ saving and loading

def save_results(res: TrainingResult, models_dir: Path, results_dir: Path) -> dict[str, Path]:
    models_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, model in res.fitted.items():
        slug = name.split(" (")[0].lower().replace(" ", "_")
        path = models_dir / f"{slug}.joblib"
        joblib.dump({"model": model, "features": res.features, "positive_class": POSITIVE,
                     "transform": "within-sample rank (pct), then per-gene z-score within the dataset",
                     "meta": res.meta, "name": name}, path, compress=3)
        paths[name] = path
    res.cv_folds.to_parquet(results_dir / "ml_cv_folds.parquet")
    res.cv_summary.to_parquet(results_dir / "ml_cv_summary.parquet")
    res.selection_frequency.rename("count").to_frame().to_parquet(results_dir / "ml_selection_frequency.parquet")
    res.external.to_parquet(results_dir / "ml_external.parquet")
    res.roc_points.to_parquet(results_dir / "ml_external_roc.parquet")
    for name, imp in res.importances.items():
        slug = name.lower().replace(" ", "_")
        imp.to_parquet(results_dir / f"ml_importance_{slug}.parquet")
    (results_dir / "ml_summary.json").write_text(json.dumps(
        {"meta": res.meta, "shuffled_check": res.shuffled_check, "confusion": res.confusion,
         "models": {k: str(v.name) for k, v in paths.items()}}, indent=2), encoding="utf-8")
    return paths


def load_model(path: Path) -> dict:
    bundle = joblib.load(path)
    for key in ("model", "features", "positive_class"):
        if key not in bundle:
            raise MLError(f"{path.name} is not a BioInsight model file (missing '{key}').")
    return bundle


def predict_with_bundle(bundle: dict, genes: pd.DataFrame) -> pd.DataFrame:
    """Score new samples (genes x samples, log2) with a saved model. For research use only."""
    missing = [f for f in bundle["features"] if f not in genes.index]
    if missing:
        raise MLError(f"{len(missing)} required genes are missing, e.g. {missing[:5]}.")
    if genes.shape[1] < 10:
        raise MLError("Scoring needs at least 10 samples, because each gene is standardised within the "
                      "new dataset before the model is applied.")
    x = study_standardise(rank_transform(genes.loc[bundle["features"]]).T)
    model = bundle["model"]
    out = pd.DataFrame({"score": scores(model, x), "predicted": np.where(model.predict(x) == 1, POSITIVE, "Normal")},
                       index=x.index)
    out.index.name = "sample_id"
    return out
