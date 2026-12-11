"""Gene expression explorer: one gene at a time, patterns across many genes, and candidates."""

from __future__ import annotations

from urllib.parse import quote

import pandas as pd
import streamlit as st

from bioinsight.analysis import genes as ga
from bioinsight.analysis.eda import top_variance_genes
from bioinsight.analysis.stats import run_de
from bioinsight.config import get_settings
from bioinsight.data.store import processed_paths
from bioinsight.ui import charts
from bioinsight.ui.theme import apply_theme, explain, kpi_card

settings = get_settings()
apply_theme()


def _key(ds):
    p = processed_paths(settings.paths["processed_data"], ds.accession)
    if not (p["genes"].exists() and p["samples"].exists()):
        return None
    return str(p["genes"]), str(p["samples"]), max(p["genes"].stat().st_mtime, p["samples"].stat().st_mtime)


@st.cache_data(max_entries=16, show_spinner="Loading expression data...")
def load(genes_path: str, samples_path: str, mtime: float):
    return pd.read_parquet(genes_path), pd.read_parquet(samples_path)


@st.cache_data(max_entries=16, show_spinner="Testing every gene...")
def de(genes_path: str, samples_path: str, mtime: float, paired: bool, alpha: float, min_fc: float):
    g, s = load(genes_path, samples_path, mtime)
    return run_de(g, s, paired=paired, alpha=alpha, min_abs_log2fc=min_fc).table


@st.cache_data(max_entries=16, show_spinner="Scoring candidates...")
def candidates(pk, vk, alpha, min_fc, consistency, robust, replicate):
    pg, ps = load(*pk)
    pde = de(*pk, True, alpha, min_fc)
    if vk is None:
        return ga.candidate_table(pde, pg, ps, None, None, None,
                                  ga.CandidateCriteria(alpha, min_fc, consistency, robust, False))
    vg, vs = load(*vk)
    vde = de(*vk, False, alpha, min_fc)
    return ga.candidate_table(pde, pg, ps, vde, vg, vs,
                              ga.CandidateCriteria(alpha, min_fc, consistency, robust, replicate))


st.title("Gene expression explorer")
st.caption("Explore individual genes and gene patterns. Everything here describes this study's data; "
           "no gene shown here is a validated diagnostic marker.")

pk, vk = _key(settings.primary_dataset), _key(settings.validation_dataset)
if pk is None:
    st.info("The primary dataset has not been processed yet. Run `scripts/preprocess.py` first.",
            icon=":material/hourglass_empty:")
    st.stop()
alpha, min_fc = settings.fdr_alpha, settings.min_abs_log2_fold_change
p_genes, p_samples = load(*pk)
p_de = de(*pk, True, alpha, min_fc)

tab_gene, tab_heat, tab_cluster, tab_cand = st.tabs(
    ["Gene lookup", "Top-gene heatmap", "Sample clustering", "Biomarker candidates"])

with tab_gene:
    explain(
        what="Shows how strongly one gene is expressed in every sample, split into normal and tumour tissue.",
        why="Summary numbers hide detail. Looking at every patient shows whether a change is consistent or "
            "driven by a few unusual samples.",
        how_to_read="Each dot is one sample; the box shows the middle half of the values. Grey lines join the "
                    "normal and tumour samples of the same patient. Lines that mostly slope the same way mean a "
                    "consistent change.",
        meaning="A consistent, large shift supports a real difference in this study. It does not show what the "
                "gene does or whether it causes disease; the NCBI Gene link gives curated background.",
    )
    sig = p_de[p_de["significant"]]
    default = sig.index[0] if len(sig) else p_de.index[0]
    c1, c2 = st.columns([2, 1])
    query = c1.text_input("Search a gene symbol", value=default, help="For example TP53, EGFR or SPP1.")
    matches = ga.find_genes(p_genes.index, query)
    if not matches:
        st.warning(f"No gene matching '{query}' in {settings.primary_dataset.accession}. Check the spelling; "
                   "genes without a unique probe mapping were removed in Phase 3.", icon=":material/search_off:")
    else:
        gene = c2.selectbox("Matching genes", matches, index=0)
        dataset_choice = st.radio("Dataset",
                                  [settings.primary_dataset.accession, settings.validation_dataset.accession],
                                  horizontal=True)
        is_primary = dataset_choice == settings.primary_dataset.accession
        key = pk if is_primary else vk
        if key is None:
            st.info("The validation dataset has not been processed yet.")
        else:
            g, s = load(*key)
            if gene not in g.index:
                st.info(f"{gene} is not measured on the {dataset_choice} chip.")
            else:
                table = de(*key, is_primary, alpha, min_fc)
                row = table.loc[gene]
                k1, k2, k3, k4 = st.columns(4)
                with k1:
                    kpi_card("log2 fold change", f"{row['log2_fold_change']:+.2f}",
                             f"×{row['fold_change']:.2f} in tumour vs normal")
                with k2:
                    kpi_card("q-value", f"{row['q_value']:.1e}", "after multiple-testing correction")
                with k3:
                    kpi_card("Result", row["call"], f"q < {alpha} and |log2FC| ≥ {min_fc}")
                with k4:
                    if is_primary:
                        cons = ga.paired_consistency(g.loc[[gene]], s).iloc[0]
                        kpi_card("Patients agreeing", f"{cons:.0%}", "same direction as the average change")
                    else:
                        auc = ga.single_gene_auc(g.loc[[gene]], s).iloc[0]
                        kpi_card("Single-gene AUC", f"{auc:.2f}", "0.5 = chance, 1 = perfect separation")
                profile = ga.gene_profile(g, s, gene)
                st.plotly_chart(charts.gene_plot(profile, gene, connect_pairs=is_primary), width="stretch")
                st.markdown(f"[Read about {gene} on NCBI Gene](https://www.ncbi.nlm.nih.gov/gene/?term="
                            f"{quote(gene)}%5Bsym%5D+AND+human%5Borgn%5D) (opens the official gene record).")

with tab_heat:
    explain(
        what="Colours many genes (rows) across all samples (columns) at once.",
        why="It shows whether groups of genes rise and fall together, and whether samples group by tissue type.",
        how_to_read="Amber = higher than that gene's own average, blue = lower, grey = average. Rows and columns "
                    "are reordered so similar ones sit together. The strip on top shows each sample's group.",
        meaning="Blocks of colour that line up with the group strip show coordinated changes between tumour and "
                "normal tissue.",
        technical="Values are z-scores per gene (subtract the gene's mean, divide by its SD). Rows are clustered "
                  "by correlation distance, columns by Euclidean distance, both average linkage. Genes chosen "
                  "from the statistics page were selected using the labels, so separation by group is expected.",
    )
    h1, h2 = st.columns(2)
    source = h1.selectbox("Genes to show", ["Top significant genes (by q-value)", "Most variable genes (label-free)"])
    n = h2.select_slider("Number of genes", options=[20, 30, 50, 100, 200], value=50)
    if source.startswith("Top significant"):
        chosen = list(p_de[p_de["significant"]].head(n).index)
        if len(chosen) < 2:
            st.info("Fewer than two significant genes; switch to the label-free option.")
            chosen = []
    else:
        chosen = list(top_variance_genes(p_genes, n).index)
    if chosen:
        data = ga.clustered_heatmap(p_genes, chosen, source)
        st.plotly_chart(charts.expression_heatmap(data, p_samples), width="stretch")
        if len(chosen) > 60:
            st.caption("Gene names are hidden above 60 rows; hover a cell to see the gene.")

with tab_cluster:
    explain(
        what="Lets the computer split the samples into groups using expression alone, then compares those "
             "groups with the real tissue labels.",
        why="If unsupervised grouping matches tumour vs normal, the difference is strong and visible without "
            "being told which sample is which.",
        how_to_read="The table counts how many tumour and normal samples ended up in each computer-made cluster. "
                    "The agreement score runs from 0 (no better than chance) to 1 (perfect match).",
        meaning="High agreement with label-free genes is good evidence of a broad expression difference. "
                "Clustering on significant genes is shown only for comparison: it is circular.",
        technical="Average-linkage hierarchical clustering on correlation distance; agreement = adjusted Rand index.",
    )
    c1, c2 = st.columns(2)
    mode = c1.radio("Genes used", ["Most variable (label-free, recommended)", "Significant genes (circular)"])
    k = c2.select_slider("Number of clusters", options=[2, 3, 4], value=2)
    res = None
    if mode.startswith("Most variable"):
        res = ga.cluster_samples(p_genes, p_samples, n_genes=1000, k=k)
    else:
        sig_genes = list(p_de[p_de["significant"]].index)
        if len(sig_genes) < 2:
            st.info("Too few significant genes for this option.")
        else:
            res = ga.cluster_samples(p_genes, p_samples, k=k, gene_list=sig_genes)
            st.warning("These genes were chosen because they differ between groups, so a good match is "
                       "expected and is not independent evidence.", icon=":material/info:")
    if res is not None:
        m1, m2 = st.columns([1, 2])
        with m1:
            kpi_card("Agreement with labels", f"{res.adjusted_rand:.2f}",
                     f"adjusted Rand index, {res.n_genes:,} genes")
        with m2:
            st.dataframe(res.crosstab.rename_axis(index="Cluster", columns="Tissue"), width="stretch")

with tab_cand:
    explain(
        what="Builds a shortlist of genes that pass several independent checks, each shown as its own column.",
        why="A single p-value is weak evidence. Requiring consistency across patients, a second test and a "
            "second study filters out fragile findings.",
        how_to_read="Each row is a gene significant in the primary study. Ticked columns are checks it passed. "
                    "'Candidate' means it passed every required check. The validation AUC is the honest measure "
                    "of how well the gene alone separates groups in new patients.",
        meaning="Candidates are hypotheses worth laboratory study. They are not diagnostic tests and must not be "
                "used to make decisions about any person's health.",
        technical="Checks: (1) q < alpha and |log2FC| ≥ threshold (paired t-test, BH); (2) robust q < alpha "
                  "(Wilcoxon, BH); (3) the same direction in at least the chosen share of patients; (4) the same "
                  "direction and q < alpha in GSE10072 (Welch, BH). Primary AUC is optimistic because the gene was "
                  "selected on the same data.",
    )
    f1, f2, f3 = st.columns(3)
    consistency = f1.select_slider("Patients agreeing at least", options=[0.7, 0.8, 0.9, 0.95], value=0.9)
    robust = f2.toggle("Require robustness test", value=True)
    replicate = f3.toggle("Require replication in GSE10072", value=vk is not None, disabled=vk is None)
    table = candidates(pk, vk, alpha, min_fc, consistency, robust, replicate)
    n_cand = int(table["is_candidate"].sum()) if len(table) else 0
    k1, k2, k3 = st.columns(3)
    with k1:
        kpi_card("Significant genes checked", f"{len(table):,}", "from the statistical analysis")
    with k2:
        kpi_card("Candidates", f"{n_cand:,}", "passed every required check")
    with k3:
        on_chip = int(table["on_validation_chip"].sum()) if len(table) else 0
        kpi_card("Measurable in GSE10072", f"{on_chip:,}", "others cannot be replicated on that chip")
    show_all = st.toggle("Show all checked genes, not only candidates", value=False)
    view = table if show_all else table[table["is_candidate"]]
    if view.empty:
        st.info("No gene passes every required check with these settings.")
    else:
        st.dataframe(view, width="stretch", column_config={
            "log2_fold_change": st.column_config.NumberColumn("log2 FC", format="%.2f"),
            "q_value": st.column_config.NumberColumn("q", format="%.1e"),
            "robust_q_value": st.column_config.NumberColumn("q (Wilcoxon)", format="%.1e"),
            "paired_consistency": st.column_config.NumberColumn("Patients agreeing", format="percent"),
            "auc_primary": st.column_config.NumberColumn("AUC primary (optimistic)", format="%.2f"),
            "log2fc_validation": st.column_config.NumberColumn("log2 FC validation", format="%.2f"),
            "q_validation": st.column_config.NumberColumn("q validation", format="%.1e"),
            "auc_validation": st.column_config.NumberColumn("AUC validation", format="%.2f"),
            "c_significant": st.column_config.CheckboxColumn("Significant"),
            "c_robust": st.column_config.CheckboxColumn("Robust"),
            "c_consistent": st.column_config.CheckboxColumn("Consistent"),
            "c_replicated": st.column_config.CheckboxColumn("Replicated"),
            "is_candidate": st.column_config.CheckboxColumn("Candidate"),
        })
        st.download_button("Download this table (CSV)", view.to_csv().encode("utf-8"),
                           file_name="biomarker_candidates.csv", mime="text/csv", icon=":material/download:")
