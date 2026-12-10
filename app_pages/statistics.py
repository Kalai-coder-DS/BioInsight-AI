"""Statistical analysis: which genes differ between tumour and normal tissue, and how sure are we?"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from bioinsight.analysis.stats import StatsError, replication, run_de
from bioinsight.config import get_settings
from bioinsight.data.store import processed_paths
from bioinsight.ui import charts
from bioinsight.ui.theme import apply_theme, explain, kpi_card

settings = get_settings()
apply_theme()


@st.cache_data(show_spinner="Testing every gene (about a second)...")
def cached_de(genes_path: str, samples_path: str, mtime: float, paired: bool, alpha: float, min_fc: float):
    genes, samples = pd.read_parquet(genes_path), pd.read_parquet(samples_path)
    res = run_de(genes, samples, paired=paired, alpha=alpha, min_abs_log2fc=min_fc)
    return res.table, res.summary()


def de_for(ds, paired: bool, alpha: float, min_fc: float):
    p = processed_paths(settings.paths["processed_data"], ds.accession)
    if not (p["genes"].exists() and p["samples"].exists()):
        return None
    mtime = max(p["genes"].stat().st_mtime, p["samples"].stat().st_mtime)
    return cached_de(str(p["genes"]), str(p["samples"]), mtime, paired, alpha, min_fc)


st.title("Statistical analysis")
st.caption("Compares tumour and normal tissue gene by gene. Results are statistical associations in this "
           "study, not proof that a gene causes cancer, and not a diagnostic test.")

with st.sidebar:
    st.markdown("**Significance settings**")
    alpha = st.select_slider("False discovery rate (q) threshold", options=[0.001, 0.01, 0.05, 0.1],
                             value=settings.fdr_alpha,
                             help="The share of 'significant' genes you are willing to accept as false alarms.")
    min_fc = st.select_slider("Minimum |log2 fold change|", options=[0.0, 0.5, 1.0, 1.5, 2.0],
                              value=settings.min_abs_log2_fold_change,
                              help="1.0 means at least a two-fold difference.")

choices = {f"{settings.primary_dataset.accession} (primary, paired)": (settings.primary_dataset, True),
           f"{settings.validation_dataset.accession} (validation, unpaired)": (settings.validation_dataset, False)}
label = st.radio("Dataset", list(choices), horizontal=True)
dataset, paired = choices[label]
try:
    result = de_for(dataset, paired, alpha, min_fc)
except StatsError as exc:
    st.error(f"The statistical test could not run: {exc}", icon=":material/error:")
    st.stop()
if result is None:
    st.info(f"{dataset.accession} has not been processed yet. Run `scripts/preprocess.py` first.",
            icon=":material/hourglass_empty:")
    st.stop()
table, summary = result

c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi_card("Genes tested", f"{summary['genes_tested']:,}", f"{summary['test']}")
with c2:
    kpi_card("Significant genes", f"{summary['significant']:,}", f"q < {alpha} and |log2FC| ≥ {min_fc}")
with c3:
    kpi_card("Higher in tumour", f"{summary['higher_in_tumour']:,}", "expression up in tumour tissue")
with c4:
    kpi_card("Lower in tumour", f"{summary['lower_in_tumour']:,}", "expression down in tumour tissue")

tab_method, tab_volcano, tab_table, tab_p, tab_rep = st.tabs(
    ["Method", "Volcano plot", "Results table", "p-value check", "Replication"])

with tab_method:
    explain(
        what="Explains which test was used for each gene and why.",
        why="The right test depends on how the samples were collected. Using the wrong one gives misleading p-values.",
        how_to_read="Read the table top to bottom: each row is one decision in the analysis.",
        meaning="Every number on this page follows from these choices. Nothing was tuned to make results look better.",
    )
    design_text = ("Each patient gave one tumour and one normal sample, so each gene is tested on the "
                   "per-patient differences. This removes person-to-person variation."
                   if paired else
                   "Tumour and normal samples are treated as two independent groups, because patient pairing "
                   "in this dataset has not been verified.")
    st.markdown(f"**Study design:** {design_text}")
    st.dataframe(pd.DataFrame([
        ("Main test", summary["test"],
         "Compares average expression between groups; robust with " + (f"{summary['n_pairs']} pairs" if paired
                                                                     else f"{summary['n_normal']} + {summary['n_tumour']} samples")),
        ("Robustness check", summary["robustness_test"], "Makes no assumption about the shape of the data"),
        ("Size of the difference", "log2 fold change", "+1 = twice as high in tumour; −1 = half as high"),
        ("Standardised effect size", summary["effect_size"], "Difference measured in standard deviations"),
        ("Multiple-testing correction", "Benjamini–Hochberg (q-value)",
         f"Testing {summary['genes_tested']:,} genes would give about {int(summary['genes_tested'] * 0.05):,} "
         "false hits at p < 0.05 by chance alone; q-values control that"),
        ("Significance rule", f"q < {alpha} and |log2FC| ≥ {min_fc}", "Needs both strong evidence and a meaningful size"),
    ], columns=["Decision", "Choice", "Why"]), hide_index=True, width="stretch")
    if summary["genes_untestable"]:
        st.caption(f"{summary['genes_untestable']} genes could not be tested (no variation or too few values).")

with tab_volcano:
    explain(
        what="Plots every gene by how much it changes (left/right) and how strong the evidence is (up).",
        why="It shows at a glance how many genes differ, in which direction, and which stand out most.",
        how_to_read="Right = higher in tumour, left = lower in tumour. Higher up = smaller p-value. Coloured "
                    "points pass both the q-value and the fold-change threshold (dotted lines). Hover a point to "
                    "see the gene.",
        meaning="Genes in the top corners are the strongest candidates for further study. A significant gene is "
                "a statistical finding in this dataset, not a confirmed biomarker.",
        technical="y = −log10 of the raw p-value; significance colour uses the BH-adjusted q-value. The horizontal "
                  "line marks the largest raw p-value that still passes the q threshold.",
    )
    st.plotly_chart(charts.volcano(table, alpha, min_fc), width="stretch")

with tab_table:
    st.caption("Sorted by q-value. Use the filters to narrow the list, and download the full table as CSV.")
    f1, f2 = st.columns([2, 1])
    query = f1.text_input("Find a gene", placeholder="e.g. SPP1", help="Case-insensitive search on gene symbols.")
    which = f2.selectbox("Show", ["Significant only", "All genes", "Higher in tumour", "Lower in tumour"])
    view = table
    if which == "Significant only":
        view = view[view["significant"]]
    elif which in ("Higher in tumour", "Lower in tumour"):
        view = view[view["call"] == which]
    if query.strip():
        view = view[view.index.str.contains(query.strip(), case=False, regex=False)]
    cols = ["log2_fold_change", "fold_change", "ci95_low", "ci95_high", "effect_size", "p_value", "q_value",
            "robust_q_value", "mean_normal", "mean_tumour", "call"]
    if view.empty:
        st.info("No genes match these filters.")
    else:
        st.dataframe(view[cols].head(2000), width="stretch", column_config={
            "log2_fold_change": st.column_config.NumberColumn("log2 FC", format="%.2f"),
            "fold_change": st.column_config.NumberColumn("Fold change", format="%.2f"),
            "ci95_low": st.column_config.NumberColumn("95% CI low", format="%.2f"),
            "ci95_high": st.column_config.NumberColumn("95% CI high", format="%.2f"),
            "effect_size": st.column_config.NumberColumn(summary["effect_size"], format="%.2f"),
            "p_value": st.column_config.NumberColumn("p", format="%.2e"),
            "q_value": st.column_config.NumberColumn("q (BH)", format="%.2e"),
            "robust_q_value": st.column_config.NumberColumn(f"q ({summary['robustness_test']})", format="%.2e"),
            "mean_normal": st.column_config.NumberColumn("Mean normal", format="%.2f"),
            "mean_tumour": st.column_config.NumberColumn("Mean tumour", format="%.2f"),
        })
        if len(view) > 2000:
            st.caption(f"Showing the first 2,000 of {len(view):,} rows; the download has all of them.")
    st.download_button("Download full results (CSV)", table.to_csv().encode("utf-8"),
                       file_name=f"{dataset.accession}_differential_expression.csv", mime="text/csv",
                       icon=":material/download:")

with tab_p:
    explain(
        what="Shows how the p-values of all genes are spread between 0 and 1.",
        why="It is a quick health check of the analysis. If no gene truly differed, the bars would be flat.",
        how_to_read="The dotted line is the height expected by chance. A tall bar at the far left means many "
                    "genes have very small p-values; the rest should be roughly flat.",
        meaning="A spike near 0 with a flat remainder is the expected healthy shape. A spike near 1 or a bumpy "
                "pattern would suggest a problem with the test or the data.",
    )
    st.plotly_chart(charts.p_histogram(table), width="stretch")
    share_low = (table["p_value"] < 0.05).mean()
    st.caption(f"{share_low:.0%} of tested genes have p < 0.05; about 5% would be expected if nothing differed.")

with tab_rep:
    explain(
        what="Checks whether genes found in the primary study change the same way in a second, independent study.",
        why="A finding that repeats in different patients, from a different hospital and chip, is far more "
            "trustworthy than one seen once.",
        how_to_read="Each point is a gene that was significant in the primary dataset. Its position compares the "
                    "fold change in both studies. Points in the top-right and bottom-left agree in direction.",
        meaning="'Replicated' means the same direction and q below the threshold in the validation study. It "
                "increases confidence but is still not clinical validation.",
        technical="Only genes measured on both chips can be compared. The validation study uses Welch's t-test "
                  "with its own BH correction; the two populations differ (never-smoking women in Taiwan vs a "
                  "mixed-smoking Italian cohort), which can lower agreement.",
    )
    other = de_for(settings.validation_dataset if paired else settings.primary_dataset, not paired, alpha, min_fc)
    if other is None:
        st.info("Both datasets must be processed to compare them.")
    else:
        prim_t, val_t = (table, other[0]) if paired else (other[0], table)
        rep = replication(prim_t, val_t, alpha)
        r1, r2, r3 = st.columns(3)
        with r1:
            kpi_card("Significant in primary", f"{rep['significant_in_primary']:,}",
                     f"{rep['measured_in_validation']:,} also on the validation chip")
        with r2:
            share = rep["same_direction"] / rep["measured_in_validation"] if rep["measured_in_validation"] else 0
            kpi_card("Same direction", f"{rep['same_direction']:,}", f"{share:.0%} of comparable genes")
        with r3:
            share = rep["replicated"] / rep["measured_in_validation"] if rep["measured_in_validation"] else 0
            kpi_card("Replicated", f"{rep['replicated']:,}", f"{share:.0%}: same direction and q < {alpha}")
        if rep["measured_in_validation"]:
            st.plotly_chart(charts.replication_scatter(rep["detail"], settings.primary_dataset.accession,
                                                       settings.validation_dataset.accession), width="stretch")
            st.caption(f"Correlation of fold changes between the studies: r = {rep['fold_change_correlation']:.2f}.")
