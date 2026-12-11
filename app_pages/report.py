"""Report builder: one printable document with the main results, ready to share."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from bioinsight.analysis.stats import StatsError
from bioinsight.config import get_settings
from bioinsight.report import SECTIONS, build_report
from bioinsight.ui.results import load_results
from bioinsight.ui.theme import apply_theme, explain

settings = get_settings()
apply_theme()

st.title("Report")
st.caption("Builds one document with the main results. Research and education only, not for diagnosis.")

explain(
    what="Collects the key results from every page into a single report you can download, print or share.",
    why="A portfolio, a supervisor or a teammate needs one readable document, not a tour of eight pages.",
    how_to_read="Choose the sections, look at the preview, then download. To get a PDF, open the HTML file in "
                "your browser and use Print > Save as PDF.",
    meaning="The report contains no new analysis. Text comes from the number-checked interpretation and tables "
            "are copied from the results.",
)

try:
    results = load_results(settings)
except StatsError as exc:
    st.error(f"The analysis could not run: {exc}", icon=":material/error:")
    st.stop()
if results is None:
    st.info("Both datasets must be processed first. Run `scripts/preprocess.py`, then come back.",
            icon=":material/hourglass_empty:")
    st.stop()
if results.ml_summary is None:
    st.info("Model results are not saved yet, so the Model performance section will say so. Train the models "
            "on the Machine learning page to include them.", icon=":material/info:")

chosen = st.multiselect("Sections to include", list(SECTIONS), default=list(SECTIONS),
                        format_func=SECTIONS.get)
if not chosen:
    st.warning("Pick at least one section.")
    st.stop()

html, md = build_report(results, project=settings.name, version=settings.version, sections=chosen)

d1, d2 = st.columns(2)
d1.download_button("Download report (HTML, printable)", html.encode("utf-8"), file_name="bioinsight_report.html",
                   mime="text/html", icon=":material/download:", type="primary")
d2.download_button("Download report (Markdown)", md.encode("utf-8"), file_name="bioinsight_report.md",
                   mime="text/markdown", icon=":material/description:")

st.subheader("Preview")
st.caption("Shown in a separate frame so the report's own styles match the downloaded file exactly.")
components.html(html, height=750, scrolling=True)
