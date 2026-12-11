# Working in VS Code (Windows)

## One-time setup

1. Install [VS Code](https://code.visualstudio.com/) and Python 3.12+ from python.org (tick "Add python.exe to PATH").
2. **File > Open Folder...** and choose the `bioinsight-ai` folder (the one that holds `app.py`).
3. Accept the prompt to install the recommended extensions (Python, Python Debugger, Pylance).
4. Open a terminal: **Terminal > New Terminal** (it opens in the project folder, PowerShell).
5. Create the environment and install everything:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
```

6. **Ctrl+Shift+P > Python: Select Interpreter** and pick `.venv\Scripts\python.exe`
   (the project settings already point to it, so it is usually selected for you).

Each time you open a new terminal, VS Code activates `.venv` automatically; if the prompt
does not start with `(.venv)`, run `.\.venv\Scripts\Activate.ps1`.

## Everyday commands (VS Code terminal)

Always call the project's own Python explicitly. On some laptops plain `python` opens a
different Python (for example one installed by MGLTools), which does not have the project's packages.

```powershell
cd C:\Users\Kalai\Downloads\working_area\bioinsight-ai
.\.venv\Scripts\python.exe scripts\check_environment.py   # verify Python and packages
.\.venv\Scripts\python.exe -m pytest                       # run all tests
.\.venv\Scripts\python.exe -m streamlit run app.py         # start the app at http://localhost:8501
.\.venv\Scripts\python.exe scripts\download_data.py        # Phase 3: download GEO files
.\.venv\Scripts\python.exe scripts\preprocess.py           # Phase 3: clean and validate data
.\.venv\Scripts\python.exe scripts\run_statistics.py       # Phase 5: test every gene, save results
.\.venv\Scripts\python.exe scripts\train_models.py         # Phase 7: train, validate and save models
.\.venv\Scripts\python.exe scripts\interpret.py             # Phase 8: write the plain-language interpretation report
.\.venv\Scripts\python.exe -m ruff check .                 # Phase 10: code style check
.\.venv\Scripts\python.exe -m pytest --cov                 # Phase 10: tests with coverage
.\.venv\Scripts\python.exe -m pytest -m slow               # Phase 10: real-size performance test
```

Stop the app with **Ctrl+C** in the terminal.

## Run and debug buttons

Open **Run and Debug** (Ctrl+Shift+D), choose a configuration from the list, and press **F5**:

| Configuration | What it does |
| --- | --- |
| Run BioInsight AI (Streamlit) | Starts the app with the debugger attached (breakpoints work in pages and src) |
| Check environment | Runs `scripts/check_environment.py` |
| Download GEO data (Phase 3) | Runs `scripts/download_data.py` |
| Preprocess data (Phase 3) | Runs `scripts/preprocess.py` |
| Run statistics (Phase 5) | Runs `scripts/run_statistics.py` |
| Train models (Phase 7) | Runs `scripts/train_models.py` |
| Write interpretation report (Phase 8) | Runs `scripts/interpret.py` |
| Run all tests | Runs pytest |
| Tests with coverage (Phase 10) | Runs pytest with a coverage table |
| Lint (Phase 10) | Runs ruff check |

## Testing panel

Open the **Testing** view (flask icon). Tests are discovered from `tests/`; click the play icon to
run all tests or one test. If nothing appears, run **Python: Configure Tests**, choose pytest and `tests`.

## Reading the documentation (Phase 12)

Open `README.md`, `docs/ARCHITECTURE.md` or `docs/METHODS.md` and press **Ctrl+Shift+V** to see the
formatted preview. To see the Mermaid diagrams in the preview, install the extension
"Markdown Preview Mermaid Support" (Ctrl+Shift+X, search for it).
