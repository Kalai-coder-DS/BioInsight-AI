"""Exploratory data analysis: look at the data before testing anything."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from bioinsight.analysis import eda
from bioinsight.config import get_settings
from bioinsight.data.store import processed_paths
from bioinsight.ui import charts
from bioinsight.ui.theme import apply_theme, explain, kpi_card

settings = get_settings()
apply_theme()


@st.cache_data(max_entries=16, show_spinner="Loading expression data...")
def load(genes_path: str, samples_path: str, mtime: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    genes = pd.read_parquet(genes_path)
    samples = pd.read_parquet(samples_path)
    return genes, samples


@st.cache_data(max_entries=16, show_spinner="Summarising samples...")
def cached_summaries(genes_path: str, samples_path: str, mtime: float):
    genes, samples = load(genes_path, samples_path, mtime)
    return (eda.class_summary(samples), eda.sample_summary(genes, samples),
            eda.missing_summary(genes), eda.group_histograms(genes, samples))


@st.cache_data(max_entries=16, show_spinner="Running PCA...")
def cached_pca(genes_path: str, samples_path: str, mtime: float, n_genes: int, scale: bool):
    genes, samples = load(genes_path, samples_path, mtime)
    return eda.run_pca(genes, samples, n_genes=n_genes, n_components=10, scale=scale)


@st.cache_data(max_entries=16, show_spinner="Computing sample correlations...")
def cached_corr(genes_path: str, samples_path: str, mtime: float, n_genes: int):
    genes, _ = load(genes_path, samples_path, mtime)
    return eda.sample_correlation(genes, n_genes)


@st.cache_data(max_entries=16, show_spinner="Checking for unusual samples...")
def cached_outliers(genes_path: str, samples_path: str, mtime: float):
    genes, samples = load(genes_path, samples_path, mtime)
    pca = eda.run_pca(genes, samples, n_genes=1000, n_components=5)
    return eda.outlier_table(genes, samples, pca, n_genes=2000), pca


st.title("Exploratory analysis")
st.caption("Descriptive only: these views describe the data. Statistical tests come on the next page (Phase 5).")

choices = {f"{d.accession} ({role})": d for role, d in
           [("primary", settings.primary_dataset), ("validation", settings.validation_dataset)]}
dataset = choices[st.radio("Dataset", list(choices), horizontal=True)]
paths = processed_paths(settings.paths["processed_data"], dataset.accession)
if not (paths["genes"].exists() and paths["samples"].exists()):
    st.info(f"{dataset.accession} has not been processed yet. Run `scripts/download_data.py` and "
            "`scripts/preprocess.py` first (see the Data processing report page).",
            icon=":material/hourglass_empty:")
    st.stop()

key = (str(paths["genes"]), str(paths["samples"]),
       max(paths["genes"].stat().st_mtime, paths["samples"].stat().st_mtime))
counts, summary, missing, hist = cached_summaries(*key)
genes, samples = load(*key)

c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi_card("Samples", str(len(samples)), " · ".join(f"{r.label} {r.samples}" for r in counts.itertuples()))
with c2:
    kpi_card("Genes", f"{genes.shape[0]:,}", "after probe-to-gene mapping")
with c3:
    kpi_card("Missing values", f"{missing['missing_values']:,}", f"{missing['missing_fraction']:.2%} of all values")
with c4:
    kpi_card("Median expression", f"{summary['median'].median():.2f}", "log2 scale, median of sample medians")

tab_samples, tab_dist, tab_quality, tab_pca, tab_corr = st.tabs(
    ["Samples", "Expression distributions", "Quality and outliers", "PCA", "Sample similarity"])

with tab_samples:
    explain(
        what="Counts how many tissue samples belong to each group.",
        why="Group sizes decide which statistical tests and model checks are fair. Very unequal groups "
            "need special care.",
        how_to_read="Each bar is one group; the label shows the count and its share of all samples.",
        meaning="Balanced groups make comparisons simpler. For GSE19804 each patient gave one tumour and "
                "one normal sample, so later tests can compare each patient with themselves.",
        technical="Labels come from the GEO sample descriptions (see the Data processing report for the "
                  "exact words used). Patient IDs come from the sample titles.",
    )
    left, right = st.columns([1, 1])
    with left:
        st.plotly_chart(charts.class_bar(counts), width="stretch")
    with right:
        pairs = samples.dropna(subset=["patient_id"]).groupby("patient_id")["label"].agg(lambda s: set(s))
        complete = int(sum(v == {"Normal", "Tumour"} for v in pairs))
        st.metric("Patients", len(pairs))
        st.metric("Patients with both a tumour and a normal sample", complete)
        st.dataframe(counts.assign(share=counts["share"].map("{:.0%}".format)), hide_index=True, width="stretch")

with tab_dist:
    explain(
        what="Shows the spread of expression values inside every sample, and for each group overall.",
        why="Samples should have similar overall distributions after normalisation. A sample that is "
            "shifted or squashed may have a technical problem rather than a biological difference.",
        how_to_read="Top: each thin box is one sample. The line is its median, the box covers the middle half "
                    "of its values, and the whiskers reach the 1st and 99th percentiles. Bottom: the share of "
                    "all values at each expression level, per group.",
        meaning="Boxes at roughly the same height mean the samples were normalised consistently. Two group "
                "curves that nearly overlap mean differences will come from specific genes, not from a "
                "global shift.",
        technical="Values are log2 expression from the GEO series matrix. Boxes use precomputed quantiles "
                  "for speed. The histogram uses 80 shared bins across both groups.",
    )
    st.plotly_chart(charts.sample_boxes(summary), width="stretch")
    st.plotly_chart(charts.group_density(hist), width="stretch")
    spread = summary["median"].max() - summary["median"].min()
    st.caption(f"Sample medians range from {summary['median'].min():.2f} to {summary['median'].max():.2f} "
               f"(a spread of {spread:.2f} log2 units).")

with tab_quality:
    explain(
        what="Checks for missing values and for samples that look unlike the rest.",
        why="One faulty sample can distort averages, tests and models. Spotting it early lets us decide "
            "openly whether to keep it.",
        how_to_read="Each sample gets two scores. 'Similarity' is its average correlation with all other "
                    "samples. 'Distance' is how far it sits from the centre of its own group in the PCA view. "
                    "A sample is flagged if either score is unusually extreme (robust z beyond 3).",
        meaning="A flag means 'look closer', not 'delete'. No sample is removed automatically; any removal "
                "would be a documented decision.",
        technical="Robust z = (x − median) / (1.4826 × MAD). Similarity uses Pearson correlation over the "
                  "2,000 most variable genes. Distance is Euclidean in PC1 to PC3 (1,000 most variable genes), "
                  "measured within each group because tumour and normal are expected to differ.",
    )
    st.write(f"**Missing values:** {missing['missing_values']:,} of {missing['total_values']:,} "
             f"({missing['genes_with_missing']} genes and {missing['samples_with_missing']} samples affected).")
    outliers, pca5 = cached_outliers(*key)
    flagged = outliers[outliers["flagged"]]
    if flagged.empty:
        st.success("No sample was flagged as unusual by either check.", icon=":material/check_circle:")
    else:
        st.warning(f"{len(flagged)} sample(s) flagged for a closer look: {', '.join(flagged.index)}.",
                   icon=":material/warning:")
    st.dataframe(
        outliers[["label", "patient_id", "mean_correlation", "z_correlation", "pca_distance", "z_distance",
                  "flagged"]].round(3),
        width="stretch",
    )

with tab_pca:
    explain(
        what="Squeezes thousands of genes into a 2-D map where each dot is one sample.",
        why="If tumour and normal samples land in different areas, the groups differ in many genes at once. "
            "It also reveals batches or odd samples.",
        how_to_read="Dots that are close have similar overall expression. The axis titles show how much of the "
                    "total variation each direction captures. Turn on 'connect pairs' to draw a line from each "
                    "patient's normal sample to their tumour sample.",
        meaning="Clear separation suggests strong, widespread expression differences. It does not tell us which "
                "genes differ or whether that is statistically significant; that is Phase 5.",
        technical="Principal component analysis on the most variable genes (chosen without using labels), "
                  "genes centred and optionally scaled to unit variance. For visualisation only: PCA here is "
                  "never fitted inside the machine-learning evaluation.",
    )
    o1, o2, o3, o4 = st.columns(4)
    n_genes = o1.select_slider("Most variable genes", options=[250, 500, 1000, 2000, 5000], value=1000,
                               help="PCA uses this many genes with the highest variance across all samples.")
    scale = o2.toggle("Scale genes", value=False, help="Give every gene equal weight (unit variance).")
    connect = o3.toggle("Connect pairs", value=dataset.accession == settings.primary_dataset.accession)
    show_flags = o4.toggle("Mark flagged samples", value=True)
    pca = cached_pca(*key, n_genes, scale)
    pcs = list(pca.explained.index)
    a1, a2 = st.columns(2)
    x_pc = a1.selectbox("Horizontal axis", pcs, index=0)
    y_pc = a2.selectbox("Vertical axis", pcs, index=1)
    highlight = list(flagged.index) if show_flags else None
    st.plotly_chart(charts.pca_scatter(pca.scores, pca.explained, x_pc, y_pc, connect, highlight), width="stretch")
    st.plotly_chart(charts.scree(pca.explained), width="stretch")
    st.caption(f"PCA used {pca.n_genes:,} genes. The bar chart shows how much variation each component explains.")
    shifts = eda.pair_shift(pca)
    if not shifts.empty:
        same_dir = (shifts["d_PC1"] > 0).mean()
        direction = max(same_dir, 1 - same_dir)
        st.write(f"**Paired view:** for {len(shifts)} patients with both samples, the tumour sample sits on the "
                 f"same side of its normal partner along PC1 in {direction:.0%} of patients.")

with tab_corr:
    explain(
        what="Compares every sample with every other sample and colours the grid by how similar they are.",
        why="Groups of similar samples should appear as blocks. It is another way to spot batches, swaps "
            "and unusual samples.",
        how_to_read="Each cell is one pair of samples; darker means more similar (correlation closer to 1). "
                    "Samples are reordered so similar ones sit together. The thin strip on top shows each "
                    "sample's group.",
        meaning="If the strip forms long single-colour runs, samples cluster by tissue type. Mixed runs "
                "mean the groups overlap in overall expression.",
        technical="Pearson correlation over the most variable genes; order from average-linkage hierarchical "
                  "clustering on distance 1 − r.",
    )
    corr_genes = st.select_slider("Most variable genes used", options=[500, 1000, 2000, 5000], value=2000)
    corr = cached_corr(*key, corr_genes)
    st.plotly_chart(charts.correlation_heatmap(corr, samples), width="stretch")
    off_diag = corr.to_numpy()[~np.eye(len(corr), dtype=bool)]
    st.caption(f"Between-sample correlations range from {off_diag.min():.3f} to {off_diag.max():.3f} "
               "(each sample's correlation with itself, always 1, is left blank).")
