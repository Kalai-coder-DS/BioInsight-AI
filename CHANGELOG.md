# Changelog

All notable changes, one entry per build phase. Versions follow `0.<phase>.0` during development.

## 1.0.0 (2026-12-11): Phase 12, Documentation and portfolio preparation
- README rewritten as the project front page (results, architecture diagram, quick start, quality).
- New `docs/ARCHITECTURE.md`, `docs/METHODS.md` (with references) and this changelog.
- About page: how the analysis works, fuller limitations, references and responsible use.
- Fix: Exploratory analysis page showed 0 patients with both a tumour and a normal sample; it now
  uses the same pairing rule as preprocessing (60 for GSE19804).
- Fix: the app now starts on Streamlit Community Cloud (`headless = true`, so Streamlit no longer
  waits for its first-run e-mail prompt); `run_app.bat` still opens the browser.
- First stable release.

## 0.11.0: Phase 11, Optimisation and deployment
- Bounded caches (`max_entries`) on every cached loader.
- "Set up data now" button on Home runs the whole pipeline in-process, with a lock file.
- `setup_windows.bat` and `run_app.bat` launchers; `.gitattributes` keeps CRLF line endings.
- Streamlit Community Cloud support and `docs/DEPLOYMENT.md`.
- Fix: Data processing page no longer fails on an older download manifest.

## 0.10.0: Phase 10, Testing and quality assurance
- End-to-end tests on synthetic GEO-shaped data; quality tests for colour contrast, edge cases and
  real-size performance (`slow` marker).
- `ruff` linting, coverage reporting and a GitHub Actions workflow (Windows + Ubuntu, Python 3.12 + 3.13).
- Logged runs for every pipeline script.
- Fix: several colours darkened so text meets WCAG contrast in light and dark mode.

## 0.9.0: Phase 9, Interactive dashboard
- Home dashboard with key numbers, key messages, workflow status and a guided tour.
- Glossary page (50 terms) and a downloadable HTML / Markdown report page.
- Shared cached results loader and grouped navigation.

## 0.8.0: Phase 8, AI-powered interpretation
- Rule-based findings, hypotheses and caveats, each linked to its evidence.
- Number-grounding check for every sentence.
- Optional Claude rewording that is rejected if it adds any number not in the evidence.

## 0.7.0: Phase 7, Machine learning
- Logistic regression, linear SVM and random forest against a majority-class baseline.
- Patient-grouped cross-validation, gene selection inside the pipeline, shuffled-label leakage check.
- One external test on GSE10072 from a different platform.

## 0.6.0: Phase 6, Gene expression intelligence
- Gene explorer, clustered heatmaps, sample clustering and documented candidate-gene criteria.

## 0.5.0: Phase 5, Statistical analysis
- Paired t-test / Wilcoxon (GSE19804) and Welch / Mann–Whitney (GSE10072) with Benjamini–Hochberg FDR.
- Volcano plots, effect sizes and replication of primary results in the validation dataset.

## 0.4.0: Phase 4, Exploratory data analysis
- Distributions, PCA, sample correlation and outlier flags.

## 0.3.0: Phase 3, Data acquisition and processing
- GEO download with checksums, parsing, labelling, log2 check, probe-to-gene mapping and QC report.

## 0.2.0: Phase 2, Environment and project architecture
- Project layout, pinned requirements, configuration file, environment check, theme and app shell.

## 0.1.0: Phase 1, Planning
- Dataset choice (GSE19804, GSE10072), scope and phase plan.
