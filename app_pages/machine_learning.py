"""Machine learning: can a model tell tumour from normal tissue in patients it has never seen?"""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from bioinsight.analysis.ml import MLError, save_results, train_and_evaluate
from bioinsight.config import get_settings
from bioinsight.data.store import processed_paths
from bioinsight.ui import charts
from bioinsight.ui.theme import apply_theme, explain, kpi_card

settings = get_settings()
apply_theme()
res_dir, model_dir = settings.paths["results"], settings.paths["models"]
summary_path = res_dir / "ml_summary.json"

st.title("Machine learning")
st.caption("Research and education only. These models separate tissue samples in public research data; they "
           "are not a diagnostic test and must never be used to make decisions about anyone's health.")


def train_now():
    data = {}
    for role, ds in (("train", settings.primary_dataset), ("test", settings.validation_dataset)):
        p = processed_paths(settings.paths["processed_data"], ds.accession)
        if not (p["genes"].exists() and p["samples"].exists()):
            st.error(f"{ds.accession} has not been processed yet. Run `scripts/preprocess.py` first.")
            return
        data[role] = (pd.read_parquet(p["genes"]), pd.read_parquet(p["samples"]))
    with st.status("Training and evaluating models (about a minute)...", expanded=True) as status:
        try:
            st.write("Cross-validating on GSE19804, split by patient...")
            res = train_and_evaluate(*data["train"], *data["test"], n_splits=settings.cv_folds,
                                     seed=settings.random_seed)
            st.write("Testing once on GSE10072 and saving models...")
            save_results(res, model_dir, res_dir)
        except MLError as exc:
            status.update(label="Training failed", state="error")
            st.error(str(exc))
            return
        status.update(label="Training complete", state="complete")
    st.cache_data.clear()


@st.cache_data(max_entries=16)
def load_results(mtime: float):
    def read(name):
        return pd.read_parquet(res_dir / name)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    imps = {}
    for name in ("Logistic regression", "Linear SVM", "Random forest"):
        path = res_dir / f"ml_importance_{name.lower().replace(' ', '_')}.parquet"
        if path.exists():
            imps[name] = pd.read_parquet(path)
    return (summary, read("ml_cv_folds.parquet"), read("ml_cv_summary.parquet"), read("ml_external.parquet"),
            read("ml_external_roc.parquet"), read("ml_selection_frequency.parquet")["count"], imps)


if not summary_path.exists():
    st.info("No trained models yet. Train them here, or run `scripts/train_models.py` in the terminal.",
            icon=":material/model_training:")
    if st.button("Train models now", type="primary", icon=":material/play_arrow:"):
        train_now()
        st.rerun()
    st.stop()

summary, folds, cv, external, roc, selection, imps = load_results(summary_path.stat().st_mtime)
meta = summary["meta"]
best = external.drop(index="Baseline (majority class)")["roc_auc"].idxmax()

k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi_card("Training samples", str(meta["n_train"]), f"{meta['n_patients']} patients, GSE19804")
with k2:
    kpi_card("External test samples", str(meta["n_test"]), f"{meta['n_test_tumour']} tumour, GSE10072")
with k3:
    kpi_card("Genes available", f"{meta['n_shared_genes']:,}", f"each model picks {meta['k_features']} per fold")
with k4:
    kpi_card("Best external AUC", f"{external.loc[best, 'roc_auc']:.3f}", best)

tab_goal, tab_cv, tab_ext, tab_check, tab_imp, tab_files = st.tabs(
    ["Goal and method", "Cross-validation", "External test", "Leakage check", "Important genes", "Saved models"])

with tab_goal:
    explain(
        what="Trains computer models to label a tissue sample as tumour or normal from its gene expression.",
        why="If a model works on patients it never saw, the expression differences are strong and general, "
            "not quirks of one dataset.",
        how_to_read="Each tab answers one question: how well do the models do inside the training study, how "
                    "well on a completely separate study, and is the evaluation honest?",
        meaning="Tumour and normal tissue usually differ strongly, so very high scores are expected. High scores "
                "show the workflow is sound; they are not a new diagnostic discovery.",
    )
    st.dataframe(pd.DataFrame([
        ("Prediction target", "Tumour (1) vs normal (0) tissue sample"),
        ("Training data", f"GSE19804: {meta['n_train']} samples from {meta['n_patients']} patients"),
        ("External test", f"GSE10072: {meta['n_test']} samples, used once after all choices were fixed"),
        ("Features", f"{meta['n_shared_genes']:,} genes measured on both chips; each sample rank-transformed, "
                     "then each gene standardised within its own study (no labels used)"),
        ("Gene selection", f"Top {meta['k_features']} genes by ANOVA F-test, chosen inside each training fold"),
        ("Baseline", "Always predicts the more common class: the score any useful model must beat"),
        ("Models", "Logistic regression (L2, C = 0.1), linear SVM (C = 0.01), random forest (300 trees)"),
        ("Validation", meta["cv"]),
    ], columns=["Choice", "Value"]), hide_index=True, width="stretch")

with tab_cv:
    explain(
        what="Shows how each model scored when trained on most patients and tested on the rest, repeated many times.",
        why="Testing on held-out patients is the honest way to estimate performance. Splitting by patient stops a "
            "model from recognising a person instead of the tissue.",
        how_to_read="Each dot is one test fold; the vertical mark is the average. AUC 0.5 is guessing and 1.0 is "
                    "perfect ranking. Balanced accuracy is the average of the tumour and normal hit rates.",
        meaning="Dots clustered near the right edge mean consistently strong performance; a wide spread means "
                "results depend on which patients were held out.",
    )
    metric = st.radio("Metric", ["ROC AUC", "Balanced accuracy", "Sensitivity", "Specificity"], horizontal=True)
    col = {"ROC AUC": "roc_auc", "Balanced accuracy": "balanced_accuracy", "Sensitivity": "sensitivity",
           "Specificity": "specificity"}[metric]
    st.plotly_chart(charts.metric_dots(folds, col, metric), width="stretch")
    table = pd.DataFrame({m: [f"{cv.loc[m, c + '_mean']:.3f} ± {cv.loc[m, c + '_std']:.3f}" for c in
                              ("roc_auc", "balanced_accuracy", "sensitivity", "specificity", "f1")]
                          for m in cv.index}, index=["ROC AUC", "Balanced accuracy", "Sensitivity",
                                                     "Specificity", "F1"]).T
    st.dataframe(table, width="stretch")
    st.caption("Mean ± standard deviation across folds.")

with tab_ext:
    explain(
        what="Tests the final models, trained on all of GSE19804, on GSE10072: different patients, hospital, "
             "country and microarray.",
        why="This is the strongest check in the project. Nothing about GSE10072 was used to build or tune the models.",
        how_to_read="ROC curves closer to the top-left corner are better. The grid counts correct and incorrect "
                    "calls at the default threshold.",
        meaning="A drop from cross-validation to here is normal and shows how much results depend on the study. "
                "A small drop suggests the expression signal generalises.",
    )
    st.plotly_chart(charts.roc_plot(roc, external["roc_auc"]), width="stretch")
    choice = st.selectbox("Confusion matrix for", [m for m in external.index if not m.startswith("Baseline")],
                          index=[m for m in external.index if not m.startswith("Baseline")].index(best))
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(charts.confusion_plot(summary["confusion"][choice]), width="stretch")
    with right:
        e = external.loc[choice]
        st.metric("Balanced accuracy", f"{e['balanced_accuracy']:.3f}")
        st.metric("Sensitivity (tumours found)", f"{e['sensitivity']:.3f}")
        st.metric("Specificity (normals kept normal)", f"{e['specificity']:.3f}")
    st.dataframe(external.round(3), width="stretch")

with tab_check:
    explain(
        what="Repeats the analysis after shuffling the tumour/normal labels at random, so there is nothing real "
             "to learn.",
        why="It proves the evaluation is honest. A leak would let a model score well even on random labels.",
        how_to_read="Left: our pipeline, which picks genes inside each training fold. Right: the common mistake "
                    "of picking genes on all samples first, then cross-validating.",
        meaning="Ours should land near 0.5 (guessing). The mistaken version scores far higher on pure noise, which "
                "is exactly the kind of inflated result this project avoids.",
        technical="Labels permuted 3 times, 5-fold StratifiedGroupKFold each. Values slightly below 0.5 are a known "
                  "property of cross-validation on pure noise and are not a problem.",
    )
    sc = summary["shuffled_check"]
    a, b = st.columns(2)
    with a:
        kpi_card("Honest pipeline, random labels", f"{sc['honest_auc_mean']:.2f}",
                 f"AUC ± {sc['honest_auc_std']:.2f}; near 0.5 = no leak")
    with b:
        kpi_card("Leaky pipeline, random labels", f"{sc['leaky_auc_mean']:.2f}",
                 f"AUC ± {sc['leaky_auc_std']:.2f}; inflated by selecting genes before splitting")

with tab_imp:
    explain(
        what="Shows which genes each final model relies on most.",
        why="It links the model back to biology and to the statistics page.",
        how_to_read="For linear models, bars to the right push a sample towards 'tumour' and bars to the left "
                    "towards 'normal'. For the random forest, longer bars mean the gene was used more.",
        meaning="Importance means 'useful to this model', not 'causes cancer'. Correlated genes can stand in for "
                "each other, so a missing gene is not necessarily unimportant.",
    )
    name = st.selectbox("Model", list(imps))
    st.plotly_chart(charts.importance_bar(imps[name], f"Top genes, {name}"), width="stretch")
    st.markdown("**Stability across cross-validation folds**")
    n_fits = int(folds[folds["model"] == "Logistic regression"].shape[0])
    stab = (selection / n_fits).rename("share of folds").head(20).to_frame()
    st.dataframe(stab, width="stretch",
                 column_config={"share of folds": st.column_config.ProgressColumn(format="percent", min_value=0,
                                                                                  max_value=1)})
    st.caption(f"How often each gene was among the {meta['k_features']} selected genes in the {n_fits} "
               "logistic-regression training folds. Genes picked almost every time are the most stable signal.")

with tab_files:
    st.markdown("Each model is saved with the exact gene list, preprocessing description and library versions, "
                "so it reloads and scores identically later.")
    files = sorted(model_dir.glob("*.joblib"))
    st.dataframe(pd.DataFrame([{"file": f.name, "size (KB)": round(f.stat().st_size / 1024, 1)} for f in files]),
                 hide_index=True, width="stretch")
    st.caption(f"Trained {meta['trained_at']} with scikit-learn {meta['sklearn']} on Python {meta['python']}, "
               f"random seed {meta['seed']}.")
    if st.button("Retrain models", icon=":material/refresh:"):
        train_now()
        st.rerun()
