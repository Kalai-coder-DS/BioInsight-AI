"""Home page: project purpose, build progress and environment status."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from bioinsight.config import get_settings
from bioinsight.data.preprocess import load_report
from bioinsight.environment import check_packages, python_ok, python_version
from bioinsight.ui.theme import apply_theme, explain, hero, kpi_card

settings = get_settings()
apply_theme()

hero(
    "BioInsight AI",
    "An explainable platform for exploring gene expression in lung cancer, built on real public data.",
    tag="Research and education only · not a diagnostic tool",
)

explain(
    what="Introduces the platform and shows how far the build has progressed.",
    why="You should always know which analyses exist yet and which are still to come.",
    how_to_read="The cards summarise the chosen datasets; the table lists every build phase and its status.",
    meaning="Only pages for completed phases appear in the sidebar. Nothing shown here is a scientific result yet.",
    technical=(
        f"Primary dataset: **{settings.primary_dataset.accession}** ({settings.primary_dataset.platform}). "
        f"External validation: **{settings.validation_dataset.accession}** "
        f"({settings.validation_dataset.platform}). Data is downloaded in Phase 3."
    ),
)

c1, c2, c3 = st.columns(3)
with c1:
    kpi_card("Primary dataset", settings.primary_dataset.accession, "Tumour vs paired normal lung tissue")
with c2:
    kpi_card("Validation dataset", settings.validation_dataset.accession, "Independent cohort for testing")
with c3:
    report = load_report(settings.paths["processed_data"], settings.primary_dataset.accession)
    if report:
        kpi_card("Data processed", "Yes", f"{report['samples_total']} samples, {report['genes']:,} genes")
    else:
        kpi_card("Data processed", "Not yet", "Run download_data.py, then preprocess.py")

st.subheader("Build progress")
phases = [
    ("1", "Project planning and scientific research", "Complete"),
    ("2", "Environment and project architecture", "Complete"),
    ("3", "Data acquisition and processing",
     "Complete" if load_report(settings.paths["processed_data"], settings.primary_dataset.accession)
     else "Code ready; run the download and preprocess scripts"),
    ("4", "Exploratory data analysis", "Complete"),
    ("5", "Statistical analysis", "Complete"),
    ("6", "Gene expression intelligence", "Complete"),
    ("7", "Machine learning", "Complete"),
    ("8", "AI-powered interpretation", "Complete"),
    ("9", "Interactive dashboard development", "Planned"),
    ("10", "Testing and quality assurance", "Planned"),
    ("11", "Optimisation and deployment", "Planned"),
    ("12", "Documentation and portfolio preparation", "Planned"),
]
st.dataframe(
    pd.DataFrame(phases, columns=["Phase", "Goal", "Status"]),
    hide_index=True,
    width="stretch",
)

with st.expander("Environment check", icon=":material/settings:"):
    ok_py = python_ok(settings.minimum_python)
    need = ".".join(map(str, settings.minimum_python))
    if ok_py:
        st.success(f"Python {python_version()} meets the minimum of {need}.")
    else:
        st.error(f"Python {python_version()} is older than the required {need}. Create the venv with Python {need}+.")
    statuses = check_packages()
    table = pd.DataFrame(
        [{"Package": s.name, "Required": s.required, "Installed": s.installed or "missing",
          "OK": "Yes" if s.ok else "No"} for s in statuses]
    )
    bad = [s.name for s in statuses if not s.ok]
    if bad:
        st.warning("These packages do not match requirements.txt: " + ", ".join(bad)
                   + ". Run: pip install -r requirements.txt")
    else:
        st.success(f"All {len(statuses)} pinned packages match requirements.txt.")
    st.dataframe(table, hide_index=True, width="stretch")
