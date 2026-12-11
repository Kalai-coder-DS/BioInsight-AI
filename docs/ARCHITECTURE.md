# BioInsight AI: Architecture

This page explains how the project is put together: what each folder does, how data moves from
NCBI GEO to the app, and why it was designed this way.

## 1. The big picture

```mermaid
flowchart LR
    subgraph Pipeline["Pipeline (scripts/ or the Home page button)"]
        D[download_data.py] --> P[preprocess.py] --> S[run_statistics.py] --> T[train_models.py] --> I[interpret.py]
    end
    GEO[(NCBI GEO)] --> D
    P --> PROC[(data/processed<br/>Parquet + QC reports)]
    S --> RES[(results/<br/>DE tables, replication)]
    T --> MOD[(models/*.joblib)]
    T --> RES
    I --> RES
    PROC --> APP[Streamlit app]
    RES --> APP
    MOD --> APP
    APP --> REP[HTML / Markdown report]
```

There are three layers:

| Layer | Folder | Job |
|---|---|---|
| Package | `src/bioinsight/` | All logic: parsing, cleaning, statistics, ML, interpretation, report building. No Streamlit inside the analysis code. |
| Scripts | `scripts/` | Thin command-line wrappers. Each one reads `config.yaml`, calls the package and writes files. |
| App | `app.py`, `app_pages/` | Reads the saved files and shows them. Every page explains its results for beginners. |

The scripts and the app call the **same functions**, so a number in the terminal and the same number
in the app always match.

## 2. Module map

```
src/bioinsight/
├── config.py            # loads config.yaml into typed settings; PROJECT_ROOT
├── environment.py       # checks Python version, packages, folders (check_environment.py)
├── logging_utils.py     # log files in logs/ + run_logged() wrapper used by every script
├── pipeline.py          # runs the five scripts in-process for the "Set up data now" button
├── dashboard.py         # workflow status (which steps are done) and the next step to run
├── glossary.py          # 50 plain-English definitions used across the app
├── report.py            # builds the downloadable HTML / Markdown report
├── llm.py               # optional Claude rewording of findings (off by default)
├── data/
│   ├── download.py      # HTTPS download, retries, SHA-256 checksums, manifest.json
│   ├── geo_parser.py    # reads GEO series-matrix files
│   ├── annotation.py    # probe -> gene symbol mapping from platform annotation
│   ├── labels.py        # tumour / normal labels and patient IDs from sample text
│   ├── preprocess.py    # log2 check, missing values, probe collapsing, QC report
│   └── store.py         # read/write Parquet + JSON outputs
├── analysis/
│   ├── eda.py           # summaries, PCA, correlation, outlier flags
│   ├── stats.py         # paired / unpaired tests, BH-FDR, replication
│   ├── genes.py         # gene explorer, clustering, heatmaps, candidate genes
│   ├── ml.py            # leakage-safe pipelines, grouped CV, external test
│   └── interpret.py     # rule-based, evidence-linked findings + number grounding check
└── ui/
    ├── theme.py         # Scientific Emerald + Arctic Teal theme, cards, nav links
    ├── charts.py        # Plotly figure builders
    └── results.py       # one cached loader for all saved results
```

## 3. Data flow, step by step

1. **Download** (`download_data.py`): fetches the two series-matrix files and platform annotations
   from NCBI over HTTPS, retries on failure and records a SHA-256 checksum and time for every file in
   `data/raw/manifest.json`.
2. **Preprocess** (`preprocess.py`): parses the files, decides whether log2 is needed with the same
   rule GEO2R uses, removes control probes and probes with too many missing values, maps probes to
   genes (one probe per gene: the one with the highest mean), assigns labels and patient IDs and
   writes Parquet files plus a QC report.
3. **Statistics** (`run_statistics.py`): differential expression for each dataset, then replication
   of the primary results in the validation dataset.
4. **Models** (`train_models.py`): patient-grouped cross-validation on GSE19804, a shuffled-label
   leakage check, then one external test on GSE10072. Saves models and metrics.
5. **Interpretation** (`interpret.py`): turns the saved numbers into findings, each linked to the
   exact evidence, and checks that every number in the text exists in that evidence.

Each step only reads what earlier steps wrote, so any step can be re-run alone.

## 4. Design decisions

| Decision | Why |
|---|---|
| Analysis code has no Streamlit imports | It can be tested with plain pytest and reused in scripts. |
| Results saved as Parquet + JSON | Fast to load, small on disk, keeps column types; JSON is human-readable. |
| One cached loader (`ui/results.py`) | Every page reads the same files once; `max_entries` keeps memory bounded. |
| All settings in `config.yaml` | Thresholds and the random seed are visible and changed in one place. |
| Fixed random seed (42) | Re-running gives the same splits and models. |
| Leakage safeguards inside the scikit-learn Pipeline | Gene selection and scaling are re-fitted in every fold, so test data never shapes the model. |
| Rule-based interpretation first, AI optional | The app works with no API key, and every sentence can be traced to a number. |
| In-process pipeline with a lock file | The Home button can set everything up, even on Streamlit Community Cloud, without two runs clashing. |
| `.bat` launchers with CRLF line endings | Double-click setup on Windows; `.gitattributes` keeps the line endings correct. |

## 5. Quality

- 193 automated tests (unit, end-to-end on synthetic GEO-shaped data, accessibility contrast, edge
  cases and one real-size performance test marked `slow`).
- `ruff` linting and about 94% line coverage.
- GitHub Actions runs lint and the full suite on Windows and Ubuntu with Python 3.12 and 3.13.

See [METHODS.md](METHODS.md) for the science and [DEPLOYMENT.md](DEPLOYMENT.md) for running online.
