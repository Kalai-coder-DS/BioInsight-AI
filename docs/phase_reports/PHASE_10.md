# Phase 10: Testing and Quality Assurance

Status: **complete, awaiting approval** (2026-12-11)

## 1. Phase objective

Show, with evidence, that BioInsight AI is correct, robust, fast enough for a laptop, readable for
everyone, and that it stays that way. This phase measures coverage, adds a code-style check, tests
the whole pipeline end to end, adds edge-case, performance and accessibility tests, fixes what those
tests found, and runs everything automatically on GitHub.

## 2. Technical explanation

| Area | What was added | Why |
| --- | --- | --- |
| Coverage | `pytest-cov`; branch coverage of the `bioinsight` package | Shows which code the tests never run |
| Code style | `ruff` (pyflakes, pycodestyle, import order, bugbear, pyupgrade), 120-character lines | Catches unused imports, risky patterns and inconsistent style |
| End-to-end test | Synthetic raw GEO files and manifest → `preprocess.py` → `run_statistics.py` → `train_models.py` → `interpret.py` → report → full app | Proves the scripts work together exactly as you run them |
| Edge cases | No significant genes, equal up/down, empty candidate list, no shared genes, external drop wording, cohort-specific caveat, empty report tables, real SDK error types, logging on crash | Unusual results must still produce correct, honest text |
| Performance | Real-size synthetic data (21,655 × 120 and 12,548 × 107): findings and full training under fixed time budgets | Confirms the i5 / 16 GB laptop target |
| Accessibility | WCAG 2.x contrast checks (4.5:1 for normal text) for the Streamlit theme in light and dark mode, the custom cards and banner, and the report | Text must be readable for people with low vision |
| Run logging | `run_logged` writes start, exit code, duration and any crash to `logs/bioinsight.log` for the five pipeline scripts | A permanent record for troubleshooting; the module was unused before |
| Continuous integration | GitHub Actions: lint + all tests (including the slow one) with coverage on Windows and Linux, Python 3.12 | Every push is checked automatically, on the same OS you use |

## 3. Folder structure changes

```text
.github/workflows/tests.yml     NEW
tests/test_end_to_end.py        NEW
tests/test_quality.py           NEW
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `pyproject.toml` | ruff, coverage and pytest-marker settings; `slow` tests skipped by default |
| `requirements-dev.txt` | pytest-cov 7.1.0, coverage 7.18.0, ruff 0.17.7 (checked on PyPI 2026-12-11) |
| `src/bioinsight/logging_utils.py` | `run_logged` wrapper |
| `scripts/*.py` (5 pipeline scripts) | Run through `run_logged` |
| `src/bioinsight/ui/theme.py`, `.streamlit/config.toml`, `src/bioinsight/report.py` | Contrast fixes (section 9) |
| Other source and test files | Lint fixes only, no behaviour change: line lengths, clearer variable names, `zip(strict=True)` where lengths must match |
| `.vscode/launch.json`, `VSCODE.md`, `README.md` | Coverage and lint commands; Quality checks section |
| `config.yaml`, `pyproject.toml`, `__init__.py`, `app_pages/home.py` | Version 0.10.0, Phase 10 complete |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

Development tools only (the app itself needs nothing new):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## 7. Execution instructions

Put `bioinsight-ai-phase10.zip` in `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase10.zip -DestinationPath . -Force
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest --cov
.\.venv\Scripts\python.exe -m pytest -m slow -s
```

**VS Code:** Run and Debug > "Lint (Phase 10)", "Tests with coverage (Phase 10)" > F5.

After you push, open your repository on GitHub > **Actions** tab to see the "tests" run on Windows and Linux.

## 8. Expected output

- `ruff check .`: `All checks passed!`
- `pytest --cov`: 180 passed, 1 deselected (the slow test), then a coverage table with a total of about 93%.
- `pytest -m slow -s`: 1 passed, and a line such as `findings 0.4 s, training 20.2 s` (your laptop may be slower;
  the budgets are 60 s and 300 s).

## 9. Testing procedure and results (QA report)

Run on 2026-12-11, Linux, Python 3.12.3, synthetic data only.

**Summary**

| Check | Result |
| --- | --- |
| Tests (default) | 180 passed |
| Tests (all, including slow) | 181 passed in 2 minutes |
| Line + branch coverage | 93% overall (was 91% before this phase) |
| Lint | 0 findings (49 found and fixed) |
| End-to-end pipeline | Passed: preprocessing finds 12 + 12 samples and 12 pairs, statistics find exactly the 40 built-in genes and 0 false ones, models are saved and tested, interpretation passes the number check, all five workflow steps show Done, the full app runs |
| Real-size performance | Findings 0.4 s, training (15 CV folds + leakage check + external test) 20.2 s |
| Accessibility | All text pairs at or above 4.5:1 in light and dark mode after the fixes below |

**Coverage by module** (lowest first)

| Module | Coverage | Note |
| --- | --- | --- |
| `logging_utils.py` | 82% | Untested lines are the fallback when config cannot load |
| `data/preprocess.py` | 84% | Untested lines are rare error branches (bad collapse setting, all probes removed) |
| `analysis/genes.py` | 90% | |
| `llm.py` | 89% | Real network calls are deliberately never made in tests |
| `config.py` | 91% | |
| All other modules | 92–100% | |

**Problems found and fixed in this phase**

| # | Problem | Severity | Fix |
| --- | --- | --- | --- |
| 1 | KPI cards were nearly unreadable in **dark mode** (contrast 2.8:1): a light card background with light text | High | Card background is now a light teal tint that works in both modes (light 11.5:1, dark 13.9:1) |
| 2 | Secondary grey text #647A74 was 4.3:1 | Medium | Darkened to #566B66 (5.4:1), also in the report |
| 3 | Banner gradient end and selected sidebar item (#167D70) were 4.4:1 behind pale text | Medium | Darker teal #136B60 (5.6:1) |
| 4 | "Waiting" status amber #B7811F was 3.2:1 | Low | #8A5F12 (5.3:1) |
| 5 | Logging module existed but was never used | Low | Wired into the five pipeline scripts |
| 6 | 49 style findings (unused imports, long lines, ambiguous names) | Low | Fixed; no behaviour change, all tests still pass |

**Known limits**

- All automated tests use synthetic data, so that they are fast, private and reproducible. The real-data
  checks are the outputs you pasted in earlier phases (for example, 21,655 genes and 1,176 significant genes).
- Chart colours were already checked for colour blindness in Phase 4. This phase checks text contrast.
- Browser screenshots were reviewed by eye; there is no automated visual regression test.

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| `No module named ruff` or `pytest_cov` | `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` |
| Slow test takes longer than the budget | Close heavy programs and run again; tell me the time it prints |
| GitHub Actions shows a red cross | Open the run in the Actions tab and copy the error text here |
| `1 deselected` in pytest output | Normal: the slow performance test only runs with `-m slow` |

## 11. Validation checklist

- [x] Unit, integration (end-to-end), edge-case, performance and accessibility tests
- [x] Coverage measured and reported (93%)
- [x] Code style check clean
- [x] Problems found by QA fixed and re-tested
- [x] Automatic testing on every push (Windows + Linux)
- [ ] First GitHub Actions run checked (after your push)

## 12. Completion status

Phase 10 is complete. Next, Phase 11 (optimisation and deployment): startup and memory tuning, a
one-click Windows launcher, and free deployment of the app on Streamlit Community Cloud.

## VS Code

See [VSCODE.md](VSCODE.md).
