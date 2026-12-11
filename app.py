"""BioInsight AI entry point.

Run with:  streamlit run app.py
Pages are registered here; later phases add their pages to PAGES.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Hosted services such as Streamlit Community Cloud install requirements.txt but not this project
# itself, so make the src/ folder importable. Harmless when `pip install -e .` was used.
_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from bioinsight.config import ensure_directories, get_settings  # noqa: E402

st.set_page_config(
    page_title="BioInsight AI",
    page_icon=":material/biotech:",
    layout="wide",
    initial_sidebar_state="expanded",
)

settings = get_settings()
ensure_directories(settings)

PAGES = {
    "Overview": [
        st.Page("app_pages/home.py", title="Home", icon=":material/home:", default=True),
    ],
    "Data": [
        st.Page("app_pages/data_processing.py", title="Data processing report", icon=":material/fact_check:"),
    ],
    "Analysis": [
        st.Page("app_pages/eda.py", title="Exploratory analysis", icon=":material/insights:"),
        st.Page("app_pages/statistics.py", title="Statistical analysis", icon=":material/science:"),
        st.Page("app_pages/gene_explorer.py", title="Gene expression explorer", icon=":material/genetics:"),
        st.Page("app_pages/machine_learning.py", title="Machine learning", icon=":material/model_training:"),
    ],
    "Insights": [
        st.Page("app_pages/interpretation.py", title="AI interpretation", icon=":material/lightbulb:"),
        st.Page("app_pages/report.py", title="Report", icon=":material/summarize:"),
    ],
    "Reference": [
        st.Page("app_pages/glossary.py", title="Glossary", icon=":material/menu_book:"),
        st.Page("app_pages/about.py", title="About and limitations", icon=":material/info:"),
    ],
}

with st.sidebar:
    st.markdown(f"### {settings.name}")
    st.caption("Transforming Genomic Data into Understandable Biological Insights")

navigation = st.navigation(PAGES)

with st.sidebar:
    st.divider()
    st.caption(f"Version {settings.version} · research and education only, not for diagnosis")

navigation.run()
