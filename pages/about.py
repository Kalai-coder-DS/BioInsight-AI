"""About page: purpose, intended use and scientific limitations."""

from __future__ import annotations

import streamlit as st

from bioinsight.config import get_settings
from bioinsight.ui.theme import apply_theme

settings = get_settings()
apply_theme()

st.title("About and limitations")

st.warning(
    "BioInsight AI is a research and educational tool. It does not diagnose disease, "
    "predict any individual's health, or recommend treatment.",
    icon=":material/warning:",
)

st.subheader("What this platform is for")
st.markdown(
    "BioInsight AI takes a real, public gene-expression study and explains it step by step: "
    "how good the data is, which genes behave differently in tumour tissue, whether a simple "
    "model can tell tumour from normal tissue in new patients, and what those results do and do not mean."
)

st.subheader("Data sources")
st.markdown(
    f"- **{settings.primary_dataset.accession}** ({settings.primary_dataset.platform}): "
    f"{settings.primary_dataset.description}.\n"
    f"- **{settings.validation_dataset.accession}** ({settings.validation_dataset.platform}): "
    f"{settings.validation_dataset.description}.\n\n"
    "Both are public NCBI Gene Expression Omnibus (GEO) series. Sample counts and quality checks "
    "will be computed from the downloaded files in Phase 3, not assumed."
)

st.subheader("Key limitations")
st.markdown(
    "- Results describe associations in archived tissue samples, not causes.\n"
    "- The primary cohort is one population (never-smoking women in Taiwan); findings may not generalise.\n"
    "- Tumour and normal tissue are usually easy to tell apart, so high model accuracy shows a sound "
    "workflow rather than a new diagnostic discovery.\n"
    "- Biomarker candidates are hypotheses that would need laboratory and clinical validation."
)
