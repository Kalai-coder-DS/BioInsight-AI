# Phase 2: Environment and Project Architecture

Status: **complete, awaiting approval** (2026-12-08)

## 1. Phase objective

Create a clean, reproducible Python project that installs the same way on any Windows laptop,
runs a themed Streamlit shell, and proves the setup works with an environment check and tests.
No biological data is loaded in this phase.

## 2. Technical explanation

- **Virtual environment (`.venv`)**: a private copy of Python for this project, so its packages
  never clash with other projects.
- **Pinned dependencies**: `requirements.txt` lists exact versions (`pandas==3.1.2`), so everyone
  gets identical behaviour. Versions were checked on PyPI on 2026-12-08, and each has a Windows
  wheel for Python 3.12.
- **Python 3.12 minimum**: the current numpy (2.5.5) and scipy (1.18.1) releases require it.
- **`src/` package layout**: reusable code lives in `src/bioinsight/` and is installed with
  `pip install -e .`. Pages, scripts and tests all import it the same way, with no path hacks.
- **`config.yaml`**: one place for dataset accessions, folder paths, random seed and analysis
  thresholds. `bioinsight.config` validates it and fails with a clear message if something is wrong.
- **Streamlit multipage navigation** (`st.navigation`): only pages from completed phases are
  registered, so the app never shows unfinished features.
- **Theme**: `.streamlit/config.toml` defines the Emerald and Teal palette for both light and dark
  themes; users switch with the app menu (Settings, then Theme).

**Change from Phase 1:** GEOparse was dropped. Installing GEOparse 2.0.4 into a clean environment
failed on import because it needs the `six` package without declaring it. Phase 3 will parse GEO
series-matrix files with pandas and `requests` instead, which is fewer dependencies and easier to explain.

## 3. Folder structure

```text
bioinsight-ai/
├── app.py
├── app_pages/
│   ├── home.py
│   └── about.py
├── src/bioinsight/
│   ├── __init__.py
│   ├── config.py
│   ├── environment.py
│   ├── logging_utils.py
│   └── ui/
│       ├── __init__.py
│       └── theme.py
├── scripts/check_environment.py
├── tests/
│   ├── test_config.py
│   ├── test_environment.py
│   └── test_app_smoke.py
├── data/raw/  data/processed/  models/  results/   (empty, .gitkeep only)
├── docs/phase_reports/PHASE_2.md
├── docs/screenshots/
├── .streamlit/config.toml
├── config.yaml
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## 4. Files created

| File | Purpose |
| --- | --- |
| `requirements.txt` / `requirements-dev.txt` | Pinned runtime packages / adds pytest |
| `pyproject.toml` | Makes `src/bioinsight` installable; pytest settings |
| `config.yaml` | Datasets, paths, seed, FDR threshold, CV folds, optional LLM switch (off) |
| `.streamlit/config.toml` | Light and dark theme, upload limit 50 MB, usage stats off |
| `.env.example`, `.gitignore` | Secrets template; keeps secrets, data and venv out of Git |
| `src/bioinsight/config.py` | Loads and validates settings, resolves paths, creates folders |
| `src/bioinsight/environment.py` | Compares installed packages with requirements.txt |
| `src/bioinsight/logging_utils.py` | Shared console and file logging |
| `src/bioinsight/ui/theme.py` | Palette, hero banner, KPI cards, "What am I looking at?" panel |
| `app.py` | Page config, sidebar, navigation |
| `app_pages/home.py` | Overview, dataset cards, build progress, live environment check |
| `app_pages/about.py` | Intended use, data sources, limitations |
| `scripts/check_environment.py` | Terminal check with exit code |
| `tests/*.py` | 34 tests: config validation, environment, page smoke tests |

## 5. Complete code

All code is in the project folder; each file above is complete, with no placeholders.

## 6. Installation requirements

- Windows 10 or 11, 64-bit
- Python 3.12 or newer from python.org (tick "Add python.exe to PATH")
- VS Code with the Python extension (recommended)
- About 1 GB free disk for the virtual environment

## 7. Execution instructions (PowerShell)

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

Command Prompt users activate with `.venv\Scripts\activate.bat` instead.

## 8. Expected output

- `check_environment.py` prints `[ OK ]` for Python, config.yaml, 14 packages and 5 writable
  folders, then `Environment ready.`
- `pytest` prints `34 passed`.
- `streamlit run app.py` opens http://localhost:8501 with the Home page (see
  `docs/screenshots/phase2_home.png`) and an About and limitations page.

## 9. Testing procedure and results

Run on 2026-12-08 in a clean Python 3.12.3 virtual environment (Linux):

| Check | Result |
| --- | --- |
| `pip install` of all pinned packages | Installed with no conflicts |
| `python scripts/check_environment.py` | All checks OK |
| `python -m pytest` | 34 passed in 3.5 s |
| `streamlit run app.py` (headless) | Health endpoint returned `ok`; Home and About rendered in Chrome |

Not yet tested on Windows itself; the Windows commands above are standard and every pinned package
publishes a `cp312 win_amd64` wheel. Please report any error you see.

## 10. Common errors and solutions

| Error | Fix |
| --- | --- |
| `py` is not recognised | Install Python 3.12 from python.org and tick "Add to PATH", or use `python -m venv .venv` |
| `running scripts is disabled on this system` | `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, then activate again |
| `No matching distribution found for numpy==2.5.5` | Your venv uses Python below 3.12; delete `.venv` and recreate with `py -3.12` |
| `ModuleNotFoundError: No module named 'bioinsight'` | Run `pip install -e .` with the venv active |
| `[FAIL] pandas: need 3.1.2, found ...` | `pip install -r requirements.txt` inside the venv |
| Port 8501 already in use | `streamlit run app.py --server.port 8502` |
| `Could not find config.yaml` | Run commands from the project folder |

## 11. Validation checklist

- [x] Python version and every pinned package verified by script
- [x] Folder structure created; data, model and secret files ignored by Git
- [x] Config validated, with tests for bad values
- [x] Light and dark themes configured
- [x] App starts and both pages render without errors
- [x] No API key needed; optional LLM disabled by default
- [x] No dataset loaded and no results claimed

## VS Code

See [VSCODE.md](VSCODE.md) for opening the project, selecting the `.venv` interpreter, terminal commands and the F5 run configurations (added in Phase 3).

## 12. Completion status

Phase 2 is complete. Next is Phase 3: download GSE19804 and GSE10072, parse metadata and probes,
verify sample counts and data quality, and build the preprocessing pipeline.
