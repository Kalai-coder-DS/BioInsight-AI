# Phase 11: Optimisation and Deployment

Status: **complete, awaiting approval and your deployment** (2026-12-11)

## 1. Phase objective

Make the app fast and light enough for a laptop and a free cloud server, make it start with a
double-click on Windows, let it prepare its own data from inside the app, and publish it as a free
public website on Streamlit Community Cloud.

## 2. Technical explanation

| Area | What was done | Why |
| --- | --- | --- |
| Measurement first | Every page timed cold and warm on full-size synthetic data (21,655 × 120 and 12,548 × 107); peak memory measured through training and all summaries | Optimise only what the numbers show |
| Results | All pages open in under about 2.2 s the first time and under 0.5 s after that; peak memory about 520 MB | Already within target, so no risky rewrites were needed |
| Cache limits | Every `st.cache_data` now has `max_entries` (16; 4 for the large shared results) | A long-running server no longer keeps old copies forever after re-runs |
| Memory between steps | The in-app pipeline frees memory (`gc.collect`) after each step | Lower peak on small cloud servers |
| In-app setup | **Set up data now** on Home runs the remaining steps using the very same script code, shows each step's output, stops at the first failure, and skips steps already done | The online app starts with no data; this also helps on the laptop |
| Safe for many visitors | A lock file prevents two setups at once; a lock left by a crash is cleared after 30 minutes | Two visitors cannot corrupt each other's files |
| Windows launchers | `setup_windows.bat` (first time) and `run_app.bat` (every time); both use `py -3.12` / `.venv` so the MGLTools Python is never used; `.gitattributes` keeps Windows line endings | Start the app without typing commands |
| Hosting without installing the project | `app.py` adds `src/` to Python's path | Streamlit Cloud installs `requirements.txt` only |
| CI | GitHub Actions now also tests Python 3.13 (4 jobs: Windows/Linux × 3.12/3.13) | Cloud hosts default to the newest Python |

## 3. Folder structure changes

```text
setup_windows.bat          NEW
run_app.bat                NEW
.gitattributes             NEW
docs/DEPLOYMENT.md         NEW
src/bioinsight/pipeline.py NEW
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `src/bioinsight/pipeline.py` | Runs the scripts in-process with captured output, lock, stop on failure |
| `app_pages/home.py` | "Set up data now" button with live progress and per-step output |
| `app.py` | Adds `src/` to the path for hosted platforms |
| `app_pages/*.py`, `ui/results.py`, `data/store.py` | Cache size limits |
| `app_pages/data_processing.py` | Bug fix: no crash when a manifest lacks a column (found during the deployment rehearsal) |
| `tests/test_end_to_end.py`, `tests/test_quality.py` | In-app pipeline, lock, failure, Home button, old manifest, launchers, entry-point path tests |
| `.github/workflows/tests.yml` | Python 3.12 and 3.13 |
| `README.md`, `config.yaml`, `pyproject.toml`, `__init__.py` | Easiest start section, version 0.11.0 |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

No new packages.

## 7. Execution instructions

Put `bioinsight-ai-phase11.zip` in `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase11.zip -DestinationPath . -Force
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest
```

Then try the launcher: in File Explorer, open `working_area\bioinsight-ai` and double-click
`run_app.bat`. (You already have `.venv`, so `setup_windows.bat` is only needed on a new computer.)

To publish online, push to GitHub (commands in the thread) and follow [../DEPLOYMENT.md](../DEPLOYMENT.md).

## 8. Expected output

- `pytest`: 188 passed, 1 deselected (189 with `-m slow` included; 1 skip if the optional AI package is not installed).
- `run_app.bat`: a black window opens and your browser shows the app.
- On Streamlit Cloud: the app opens empty; after **Set up data now** it shows the same numbers as your laptop.

## 9. Testing procedure and results

Run on 2026-12-11.

| Check | Result |
| --- | --- |
| All tests, Linux, Python 3.12 | 189 passed (including slow), coverage 94% |
| Python 3.13, requirements only | All packages install; test suite passes |
| Cloud rehearsal | Clean copy of the repository, fresh environment with **only** `requirements.txt` (project not installed), app started, **Set up data now** clicked in a real browser: all steps finished, Home showed the results, Statistics, Machine learning and Report pages opened with no errors |
| Bug found by the rehearsal | Data processing page crashed when the download manifest lacked the `downloaded_at` column. Fixed and tested |
| Page speed (full-size data) | Cold 0.1–2.2 s per page; warm 0.00–0.42 s |
| Memory (full-size data) | 190 MB after imports, 520 MB peak after training and all summaries |
| Launchers | Windows line endings, `py -3.12`, `.venv` paths checked by tests |

**Not tested here:** the real GEO download from inside the cloud (NCBI is blocked from my test
machine), and double-clicking the `.bat` files on Windows. Your first run of each is the real test;
please report what you see.

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| `run_app.bat` says "not set up yet" | Double-click `setup_windows.bat` first |
| `setup_windows.bat` says Python 3.12 not found | Install Python 3.12 (64-bit) from python.org, tick "py launcher" |
| Windows blocks the .bat ("Windows protected your PC") | Click More info > Run anyway (the file is plain text; you can open it in Notepad to check) |
| Cloud build fails | Manage app > logs; paste the red text into the thread |
| Cloud app "over its resource limits" | Manage app > Reboot, then Set up data now again |
| Set up data stops at a step | Open the red "Failed" box and paste its text into the thread |

## 11. Validation checklist

- [x] Performance measured; pages fast at full size
- [x] Memory measured and bounded for long-running servers
- [x] One-click Windows start
- [x] App can prepare its own data
- [x] Deployment rehearsed with requirements only, on Python 3.12 and 3.13
- [ ] Your Streamlit Cloud app is live (needs your sign-in)

## 12. Completion status

Phase 11 is complete. Next, Phase 12 (documentation and portfolio preparation): final README,
architecture and methods write-up, interview preparation, and the final ZIP.

## VS Code

See [VSCODE.md](VSCODE.md).
