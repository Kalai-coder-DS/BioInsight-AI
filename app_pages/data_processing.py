"""Data processing report: what was downloaded, how it was cleaned, and what is left."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from bioinsight.config import get_settings
from bioinsight.data.download import load_manifest
from bioinsight.data.store import processed_paths, read_if_present
from bioinsight.ui.theme import apply_theme, explain, kpi_card

settings = get_settings()
apply_theme()

st.title("Data processing report")
explain(
    what="Shows how the raw GEO files were checked and cleaned before any analysis.",
    why="Analyses are only as trustworthy as the data behind them. Every cleaning step is listed so "
        "nothing happens out of sight.",
    how_to_read="Pick a dataset. The cards give the key counts; the table below lists each step and its result.",
    meaning="These are facts about the data files, not biological findings.",
    technical=(
        "Pipeline: parse series matrix, check duplicates, GEO2R log2 rule, remove probes missing in more "
        f"than {settings.preprocessing.max_missing_fraction:.0%} of samples, map probes to single gene symbols, "
        f"collapse probes per gene by '{settings.preprocessing.collapse_method}', label samples by regex, "
        "check tumour/normal pairing. No step uses the class labels to change values, so there is no label leakage."
    ),
)

choices = {f"{d.accession} ({role})": d for role, d in
           [("primary", settings.primary_dataset), ("validation", settings.validation_dataset)]}
dataset = choices[st.radio("Dataset", list(choices), horizontal=True)]
paths = processed_paths(settings.paths["processed_data"], dataset.accession)
report = read_if_present(paths["report"], "json")

if report is None:
    st.info(
        f"{dataset.accession} has not been processed yet. In a terminal in the project folder run:\n\n"
        "```\npython scripts/download_data.py\npython scripts/preprocess.py\n```",
        icon=":material/hourglass_empty:",
    )
    st.stop()

c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi_card("Samples", str(report["samples_total"]),
             " · ".join(f"{k} {v}" for k, v in sorted(report["samples_by_label"].items())))
with c2:
    kpi_card("Genes", f"{report['genes']:,}", f"from {report['probes_in_matrix']:,} probes")
with c3:
    p = report["pairing"]
    kpi_card("Complete pairs", str(p["complete_pairs"]), f"{p['patients']} patients")
with c4:
    kpi_card("Missing values", f"{report['missing_values_total']:,}", "in the raw table")

for warning in report["warnings"]:
    st.warning(warning, icon=":material/warning:")
for note in report["notes"]:
    st.caption(note)

steps = pd.DataFrame([
    ("Probes in series matrix", f"{report['probes_in_matrix']:,}"),
    ("Duplicate probe IDs", report["duplicate_probe_ids"]),
    ("Samples with identical values", len(report["identical_sample_pairs"])),
    ("Raw value range", f"{report['value_range_before'][0]:.3g} to {report['value_range_before'][1]:.3g}"),
    ("log2 transform applied", "Yes" if report["log2_applied"] else "No (already log scale)"),
    ("Probes removed for missing values", report["probes_removed_missing"]),
    ("Annotation probes (controls excluded)", f"{report['annotation_probes']:,}"),
    ("Annotation probes without a gene symbol", f"{report['annotation_no_symbol']:,}"),
    ("Annotation probes matching several genes", f"{report['annotation_multi_symbol']:,}"),
    ("Probes mapped to one gene", f"{report['probes_mapped']:,}"),
    ("Genes after collapsing probes", f"{report['genes']:,}"),
], columns=["Step", "Result"])
st.subheader("Processing steps")
st.dataframe(steps.astype(str), hide_index=True, width="stretch")
with st.expander("How was the log2 decision made?"):
    st.write(report["log2_rule"])

samples = read_if_present(paths["samples"], "table")
if samples is not None:
    st.subheader("Sample table")
    st.caption("Each row is one tissue sample. 'label' was assigned from the GEO description; "
               "'label_evidence' shows the exact words that decided it.")
    cols = [c for c in ["title", "label", "label_evidence", "patient_id"] if c in samples] + \
           [c for c in samples.columns if c.startswith("char_")]
    st.dataframe(samples[cols], width="stretch")

manifest = load_manifest(settings.paths["raw_data"])
files = [r for r in manifest.values() if r["accession"] in (dataset.accession, dataset.platform)]
if files:
    with st.expander("Source files and checksums"):
        # reindex: an older or hand-edited manifest may lack a column; show it empty instead of failing
        st.dataframe(pd.DataFrame(files).reindex(columns=["path", "url", "size_bytes", "sha256", "downloaded_at"]),
                     hide_index=True, width="stretch")
