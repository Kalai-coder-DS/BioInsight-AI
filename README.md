# BioInsight AI

**An explainable bioinformatics platform for lung cancer gene expression**
*Transforming genomic data into understandable biological insights*

[![tests](https://github.com/Kalai-coder-DS/BioInsight-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/Kalai-coder-DS/BioInsight-AI/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-167D70)
![Streamlit](https://img.shields.io/badge/app-Streamlit-167D70)

BioInsight AI takes a real public gene-expression study of lung cancer, tumour tissue versus paired
normal tissue from the same patients (NCBI GEO **GSE19804**), and walks through it from raw files
to plain-English conclusions. Every result is checked against an independent second study
(**GSE10072**). Every page explains what it shows in simple language first, with technical detail
on demand.

> Research and education only. Not a diagnostic or treatment tool.

## What it does

| Step | Question it answers | Highlights |
| --- | --- | --- |
| Data processing | Is the data complete and trustworthy? | Checksummed downloads, automatic log2 detection, probe-to-gene mapping, label and pairing checks, QC report |
| Exploratory analysis | Do tumour and normal samples look different? | PCA (genes chosen without labels), clustered correlation heatmap, robust outlier flags |
| Statistical analysis | Which genes change, and how sure are we? | Paired t-test with Wilcoxon check, Welch t-test with Mann–Whitney check, Benjamini–Hochberg FDR, effect sizes, volcano plot, replication in the second study |
| Gene explorer | What does one gene do? Which are worth following up? | Per-patient plots, clustering, biomarker candidates that must pass four checks |
| Machine learning | Can a model recognise tumour tissue in new patients? | Patient-grouped cross-validation, selection inside each fold, shuffled-label leakage check, one external test on a different study and chip |
| AI interpretation | What does it all mean? | Rule-based, evidence-linked statements; an automatic check blocks any number not in the results; optional Claude rewording, off by default |
| Report and glossary | How do I share and understand it? | Printable HTML/Markdown report; 50-term plain-language glossary |

## Results on the real data

These figures come from running the pipeline on the downloaded GEO files:

| | GSE19804 (primary) | GSE10072 (validation) |
| --- | --- | --- |
| Samples | 60 tumour, 60 normal | 58 tumour, 49 normal |
| Tumour/normal pairs | 60 | 33 apparent pairs (not confirmed, so analysed as unpaired) |
| Genes after quality control | 21,655 | 12,548 |

- **1,176 genes** differ clearly between tumour and normal tissue in GSE19804 (q < 0.05 and at least a
  two-fold change): 377 higher and 799 lower in tumour.
- Example: **SPOCK2** is about 5.5-fold lower in tumour tissue (log2 fold change −2.47, q = 3.0 × 10⁻²²),
  and 98% of patients show the change in the same direction.

Model scores, replication rates and candidate genes are shown in the app. Run the pipeline to see them.

<!-- SCREENSHOTS: save your own screenshots of the running app in docs/screenshots/ with these names,
     then delete this comment line and the closing comment line below so the images appear.
## Screenshots

| Home dashboard | Statistics (volcano plot) |
| --- | --- |
| ![Home](docs/screenshots/home.png) | ![Statistics](docs/screenshots/statistics.png) |
| **Machine learning** | **Interpretation** |
| ![Machine learning](docs/screenshots/machine_learning.png) | ![Interpretation](docs/screenshots/interpretation.png) |
END OF SCREENSHOTS -->

## Architecture

```mermaid
flowchart LR
    GEO[(NCBI GEO)] -->|download_data.py<br/>checksums| RAW[data/raw]
    RAW -->|preprocess.py<br/>log2, mapping, labels, QC| PROC[data/processed<br/>Parquet]
    PROC -->|run_statistics.py| STATS[results/<br/>differential expression]
    PROC -->|train_models.py| ML[models/*.joblib<br/>results/ml_*]
    STATS --> INT[interpret.py<br/>evidence-linked findings]
    ML --> INT
    PROC --> APP
    STATS --> APP
    ML --> APP
    INT --> APP[Streamlit app<br/>10 pages]
    APP --> REP[HTML / Markdown report]
```

The reusable package is in `src/bioinsight/` (data, analysis, interpretation, UI). The scripts and
the app call the same functions, so the terminal and the app always agree. Details:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Scientific methods and references:
[docs/METHODS.md](docs/METHODS.md).

## Quick start (Windows)

**Easiest:** double-click `setup_windows.bat` once, then `run_app.bat`. On the Home page, press
**Set up data now**.

**Or in PowerShell or the VS Code terminal** (Python 3.12+, 64-bit):

```powershell
cd path\to\bioinsight-ai
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe scripts\check_environment.py
.\.venv\Scripts\python.exe scripts\download_data.py
.\.venv\Scripts\python.exe scripts\preprocess.py
.\.venv\Scripts\python.exe scripts\run_statistics.py
.\.venv\Scripts\python.exe scripts\train_models.py
.\.venv\Scripts\python.exe scripts\interpret.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

VS Code users: [docs/phase_reports/VSCODE.md](docs/phase_reports/VSCODE.md).
Publish it online for free: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

Runs on an ordinary laptop (tested target: Intel i5, 16 GB RAM, no GPU). Full model training takes
about 20 seconds; the app's pages open in about 2 seconds or less.

## Quality

- 189 automated tests: unit tests, an end-to-end pipeline test, app page tests, edge cases,
  accessibility (WCAG colour contrast in light and dark mode), and a real-size performance test.
- 94% line and branch coverage; `ruff` code-style check clean.
- GitHub Actions runs everything on Windows and Linux, Python 3.12 and 3.13, on every push.
- All tests use synthetic data, clearly labelled, so they are fast and private and never mistaken for results.

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest --cov
.\.venv\Scripts\python.exe -m pytest -m slow
```

## Design principles

1. **No invented results.** Every number is computed from the downloaded data. Interpretation sentences
   are number-checked against the results automatically.
2. **No data leakage.** Genes are selected and scaled inside each training fold, folds are split by
   patient, and the external study is used once.
3. **Explain everything.** Each page has a "What am I looking at?" panel: what, why, how to read it,
   and what it means.
4. **Honest limits.** Findings, hypotheses and caveats are kept separate and labelled.

## Optional: AI rewording

The AI interpretation page works fully offline. To let Claude reword the summary as well:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-llm.txt
$env:BIOINSIGHT_LLM_API_KEY = "your-key"     # this terminal only; never commit a key
```

Then set `llm: enabled: true` in `config.yaml`. Only the finished statements are sent, never data,
and any AI answer containing a number that is not in the results is rejected.

## Project layout

```text
bioinsight-ai/
├── app.py                  # entry point and page navigation
├── app_pages/              # one file per page
├── src/bioinsight/         # package: config, data, analysis, interpretation, report, ui
├── scripts/                # download, preprocess, statistics, training, interpretation
├── tests/                  # pytest suite (synthetic data only)
├── docs/                   # architecture, methods, deployment, phase reports
├── .github/workflows/      # continuous integration
├── setup_windows.bat, run_app.bat
├── config.yaml             # datasets, paths, thresholds
└── requirements*.txt       # pinned dependencies
```

Data, models, results and logs are created locally and are not committed.

## Limitations

- Associations in archived tissue, not causes. Nothing here diagnoses anyone.
- The primary cohort is one population (never-smoking women in Taiwan).
- Tumour and normal tissue are usually easy to tell apart, so high model accuracy shows a sound
  workflow rather than a clinical discovery.
- Biomarker candidates are hypotheses that need laboratory and clinical validation.

## Data sources and references

- GSE19804: Lu TP et al. *Cancer Epidemiol Biomarkers Prev* 2010;19(10):2590-7.
- GSE10072: Landi MT et al. *PLoS ONE* 2008;3(2):e1651.
- Barrett T et al. NCBI GEO: archive for functional genomics data sets. *Nucleic Acids Res* 2013;41:D991-5.

Data is downloaded from NCBI GEO by script and is not redistributed in this repository.
More references: [docs/METHODS.md](docs/METHODS.md).

## Author

Built by Kalai ([Kalai-coder-DS](https://github.com/Kalai-coder-DS)) as a portfolio project in
bioinformatics and data science. Build history: [CHANGELOG.md](CHANGELOG.md).
