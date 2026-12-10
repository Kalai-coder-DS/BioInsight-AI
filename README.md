# BioInsight AI

**AI-Powered Bioinformatics & Genomic Data Intelligence Platform**
*Transforming Genomic Data into Understandable Biological Insights*

BioInsight AI is an explainable Streamlit platform that analyses a real public gene-expression
study, lung cancer tumour vs paired normal tissue (GEO **GSE19804**), and validates findings on an
independent cohort (GEO **GSE10072**). Every page explains its analysis in plain language first,
with technical detail on demand.

> Research and education only. Not a diagnostic or treatment tool.

## Status

| Phase | Goal | Status |
| --- | --- | --- |
| 1 | Project planning and scientific research | Complete |
| 2 | Environment and project architecture | Complete |
| 3 to 12 | Data, EDA, statistics, gene intelligence, ML, interpretation, dashboard, QA, deployment, docs | Planned |

## Quick start (Windows, PowerShell)

Requires **Python 3.12 or newer** (64-bit). Check with `py -3.12 --version`.

```powershell
cd path\to\bioinsight-ai
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
python scripts\check_environment.py
python -m pytest
streamlit run app.py
```

If PowerShell blocks activation, run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`.

## Project layout

```text
bioinsight-ai/
├── app.py                 # entry point and page navigation
├── pages/                 # one file per dashboard page
├── src/bioinsight/        # reusable Python package (config, environment, ui, later: data, stats, ml)
├── scripts/               # command-line tools (environment check; later: download, preprocess, train)
├── tests/                 # pytest suite
├── data/raw, data/processed, models/, results/, logs/   # generated locally, not committed
├── docs/                  # phase reports and screenshots
├── .streamlit/config.toml # theme (light and dark) and server settings
├── config.yaml            # dataset accessions, paths, analysis settings
└── requirements.txt       # pinned dependencies
```

## Data sources

- GSE19804: Lu TP et al., 2010, *Cancer Epidemiology, Biomarkers & Prevention*.
- GSE10072: Landi MT et al., 2008, *PLoS ONE*.

Data is downloaded from NCBI GEO by script (Phase 3) and is not redistributed in this repository.
