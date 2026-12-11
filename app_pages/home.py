"""Home dashboard: headline results, workflow status, a guided tour of the app, and build progress."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from bioinsight import pipeline
from bioinsight.analysis.stats import StatsError
from bioinsight.config import get_settings
from bioinsight.dashboard import next_step, workflow_status
from bioinsight.environment import check_packages, python_ok, python_version
from bioinsight.ui.results import load_results
from bioinsight.ui.theme import apply_theme, explain, hero, kpi_card, nav_link

settings = get_settings()
apply_theme()
P, V = settings.primary_dataset, settings.validation_dataset

hero(
    "BioInsight AI",
    "An explainable platform for exploring gene expression in lung cancer, built on real public data.",
    tag="Research and education only · not a diagnostic tool",
)

explain(
    what="A one-screen overview: the main results, what still needs to run, and where to go next.",
    why="You can see the big picture in a minute, then open the page that answers your question.",
    how_to_read="The four cards are headline numbers from the analysis. 'Key messages' are the checked plain-English "
                "summaries. The tour below lists each page and the question it answers.",
    meaning="Every number here comes from the same results as the detailed pages. Click through to check any of them.",
    technical=f"Primary dataset **{P.accession}** ({P.platform}), paired design. External validation "
              f"**{V.accession}** ({V.platform}), unpaired. Thresholds: q < {settings.fdr_alpha}, "
              f"|log2FC| ≥ {settings.min_abs_log2_fold_change} (config.yaml).",
)

# ------------------------------------------------------------------ headline results
try:
    results = load_results(settings)
except StatsError as exc:
    results = None
    st.error(f"The analysis could not run: {exc}", icon=":material/error:")

if results is not None:
    ev = {f.id: f.evidence for f in results.findings}
    data_p = ev.get(f"data_{P.accession}", {})
    de = ev.get(f"de_{P.accession}", {})
    rep = ev.get("replication", {})
    ext = ev.get("ml_external")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Samples analysed", f"{data_p.get('tumour_samples', 0) + data_p.get('normal_samples', 0):,}",
                 f"{data_p.get('complete_pairs', 0)} patient pairs, {P.accession}")
    with c2:
        kpi_card("Genes clearly changed", f"{de.get('significant', 0):,}",
                 f"{de.get('higher_in_tumour', 0):,} up, {de.get('lower_in_tumour', 0):,} down in tumour")
    with c3:
        share = rep.get("same_direction_share")
        kpi_card("Same direction in 2nd study", f"{share * 100:.0f}%" if share is not None else "–",
                 f"{rep.get('same_direction', 0):,} of {rep.get('measured_in_validation', 0):,} genes in {V.accession}")
    with c4:
        if ext:
            kpi_card("Model AUC, new study", f"{ext['external_auc']:.2f}", f"tested once on {V.accession}")
        else:
            kpi_card("Model AUC, new study", "Not yet", "train models to see this")

    st.subheader("Key messages")
    keys = [f for f in results.findings if f.id.startswith(("pca_", "de_", "replication", "ml_external"))]
    for f in keys:
        st.markdown(f"- **{f.title}{'' if f.title.endswith('?') else '.'}** {f.text}")
    nav_link("app_pages/interpretation.py", "See every finding with its evidence",
             ":material/lightbulb:")
else:
    st.info("No results yet. Follow the steps below to download and process the data.",
            icon=":material/hourglass_empty:")

# ------------------------------------------------------------------ workflow
st.subheader("Workflow")
steps = workflow_status(settings)
nxt = next_step(steps)
st.dataframe(pd.DataFrame({"Step": [s.name for s in steps],
                           "Status": ["Done" if s.done else "To do" for s in steps]}),
             hide_index=True, width="stretch")
if nxt:
    st.markdown(f"**Next step:** {nxt.name}. In the VS Code terminal, run:")
    st.code(nxt.command, language="powershell")
    st.markdown("Or let the app run every remaining step for you. The first time, this downloads both studies "
                "from NCBI GEO and takes a few minutes.")
    if st.button("Set up data now", icon=":material/play_circle:", type="primary"):
        with st.status("Preparing the data...", expanded=True) as status:
            try:
                done = pipeline.run_remaining(settings, on_step=lambda name: st.write(f"Running: {name}..."))
            except pipeline.PipelineBusy as exc:
                done = []
                status.update(label=str(exc), state="error")
            for r in done:
                with st.expander(f"{'Done' if r.ok else 'Failed'}: {r.step} ({r.seconds:.0f} s)",
                                 expanded=not r.ok):
                    st.code(r.output or "(no output)", language="text")
            if done and all(r.ok for r in done):
                status.update(label="All steps finished. Reloading the results...", state="complete")
                st.cache_data.clear()
                st.rerun()
            elif done:
                status.update(label=f"Stopped at: {done[-1].step}. See the message below.", state="error")
else:
    st.success("Every step has been run. Results are up to date with the saved files.", icon=":material/task_alt:")

# ------------------------------------------------------------------ guided tour
st.subheader("Guided tour")
TOUR = [
    ("app_pages/data_processing.py", "Data processing report", ":material/fact_check:",
     "Is the data complete and trustworthy?"),
    ("app_pages/eda.py", "Exploratory analysis", ":material/insights:",
     "Do tumour and normal samples look different overall?"),
    ("app_pages/statistics.py", "Statistical analysis", ":material/science:",
     "Which genes change, and how sure are we?"),
    ("app_pages/gene_explorer.py", "Gene expression explorer", ":material/genetics:",
     "What does one gene do? Which genes are worth a closer look?"),
    ("app_pages/machine_learning.py", "Machine learning", ":material/model_training:",
     "Can a model recognise tumour tissue in new patients?"),
    ("app_pages/interpretation.py", "AI interpretation", ":material/lightbulb:",
     "What does it all mean, in plain English?"),
    ("app_pages/report.py", "Report", ":material/summarize:", "How do I share the results?"),
    ("app_pages/glossary.py", "Glossary", ":material/menu_book:", "What does this word mean?"),
]
cols = st.columns(2)
for i, (path, label, icon, question) in enumerate(TOUR):
    with cols[i % 2].container(border=True):
        nav_link(path, f"{i + 1}. {label}", icon)
        st.caption(question)

# ------------------------------------------------------------------ build progress and environment
with st.expander("Build progress", icon=":material/construction:"):
    phases = [
        ("1", "Project planning and scientific research", "Complete"),
        ("2", "Environment and project architecture", "Complete"),
        ("3", "Data acquisition and processing", "Complete" if results is not None
         else "Code ready; run the download and preprocess scripts"),
        ("4", "Exploratory data analysis", "Complete"),
        ("5", "Statistical analysis", "Complete"),
        ("6", "Gene expression intelligence", "Complete"),
        ("7", "Machine learning", "Complete"),
        ("8", "AI-powered interpretation", "Complete"),
        ("9", "Interactive dashboard development", "Complete"),
        ("10", "Testing and quality assurance", "Complete"),
        ("11", "Optimisation and deployment", "Complete"),
        ("12", "Documentation and portfolio preparation", "Complete"),
    ]
    st.dataframe(pd.DataFrame(phases, columns=["Phase", "Goal", "Status"]), hide_index=True, width="stretch")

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
