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
| 3 | Data acquisition and processing | Complete (GSE19804: 60 tumour + 60 normal, 60 pairs; GSE10072: 58 tumour + 49 normal) |
| 4 | Exploratory data analysis | Complete |
| 5 | Statistical analysis | Complete |
| 6 | Gene expression intelligence | Complete |
| 7 | Machine learning | Complete |
| 8 | AI-powered interpretation (evidence-linked, number-checked; optional Claude rewording) | Complete |
| 9 | Interactive dashboard (results overview, guided tour, glossary, report builder) | Complete |
| 10 | Testing and quality assurance (180 tests, 93% coverage, lint, accessibility, CI) | Complete |
| 11 | Optimisation and deployment (one-click Windows launchers, in-app data setup, Streamlit Cloud guide) | Complete |
| 12 | Documentation and portfolio preparation | Planned |

## Easiest start (Windows)

Double-click `setup_windows.bat` once, then `run_app.bat` every time. On the Home page press
**Set up data now**. To publish the app online for free, follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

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
python scripts\download_data.py
python scripts\preprocess.py
streamlit run app.py
```

If PowerShell blocks activation, run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`.

## Working in VS Code

Open the `bioinsight-ai` folder in VS Code (File > Open Folder), use **Terminal > New Terminal** for the commands above, and press **F5** to run the app with the "Run BioInsight AI (Streamlit)" configuration. Full guide: [docs/phase_reports/VSCODE.md](docs/phase_reports/VSCODE.md).

## Quality checks

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m ruff check .                       # code style
.\.venv\Scripts\python.exe -m pytest --cov                      # tests + coverage
.\.venv\Scripts\python.exe -m pytest -m slow                    # real-size performance test
```

GitHub Actions runs the same checks on Windows and Linux on every push
(`.github/workflows/tests.yml`).

## Optional: AI rewording

The **AI interpretation** page works fully offline: every sentence comes from fixed rules and every
number is checked against the results. If you also want Claude to reword the summary:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-llm.txt
$env:BIOINSIGHT_LLM_API_KEY = "your-key"     # this terminal only; never commit a key
```

Then set `llm: enabled: true` in `config.yaml`. Only the findings text and numbers are sent, and
any AI answer containing a number that is not in the results is rejected.

## Project layout

```text
bioinsight-ai/
├── app.py                 # entry point and page navigation
├── app_pages/                 # one file per dashboard page
├── src/bioinsight/        # reusable Python package (config, environment, ui, later: data, stats, ml)
├── scripts/               # check_environment, download_data, preprocess, run_statistics, train_models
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
