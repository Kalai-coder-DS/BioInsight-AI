# Phase 5: Statistical Analysis

Status: **complete, awaiting approval and your real-data run** (2026-12-10)

## 1. Phase objective

Test every gene for a difference between tumour and normal lung tissue, measure how big each
difference is, correct for testing thousands of genes at once, check the findings with a second
test that makes fewer assumptions, and see whether they repeat in the independent GSE10072 cohort.

## 2. Technical explanation

| Decision | GSE19804 (primary) | GSE10072 (validation) | Why |
| --- | --- | --- | --- |
| Design | Paired: 60 patients, each with tumour + normal | Unpaired: 58 tumour vs 49 normal | Pairing in GSE10072 is not verified, so it is not assumed |
| Main test | Paired t-test on per-patient differences | Welch's t-test (unequal variances) | Standard for log2 microarray data with these sample sizes |
| Robustness check | Wilcoxon signed-rank | Mann–Whitney U | No normality assumption; agreement with the t-test adds confidence |
| Size of change | log2 fold change = mean tumour − mean normal (log scale), with 95% confidence interval | same | +1 = twice as high in tumour |
| Standardised effect | Cohen's d_z (mean difference / SD of differences) | Hedges' g (small-sample corrected) | Comparable across genes with different variability |
| Multiple testing | Benjamini–Hochberg FDR (q-values) | same, within the dataset | ~21,655 tests at p < 0.05 would give ~1,000 false hits by chance |
| Significance rule | q < 0.05 and abs(log2 FC) ≥ 1 (both adjustable on the page) | same | Requires strong evidence and a meaningful size |
| Replication | Genes significant in GSE19804 and measured in GSE10072: same direction and q < 0.05 there | | Independent confirmation in different patients, hospital and chip |

**Correctness and leakage:** each test uses only that gene's own values; no gene is pre-selected using
labels before testing, and the thresholds are fixed in `config.yaml` (the page sliders only change the
display). Genes with no variation are reported as untestable and excluded from the correction.

## 3. Folder structure changes

```text
src/bioinsight/analysis/stats.py     NEW
app_pages/statistics.py              NEW
scripts/run_statistics.py            NEW
tests/test_stats.py                  NEW
results/                             filled by run_statistics.py (not committed)
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `src/bioinsight/analysis/stats.py` | Vectorised paired and unpaired tests, BH q-values, effect sizes, confidence intervals, replication check |
| `src/bioinsight/ui/charts.py` | Volcano plot (WebGL, top genes labelled), p-value histogram, replication scatter |
| `app_pages/statistics.py` | Statistical analysis page: KPI cards and tabs Method, Volcano plot, Results table (search, filter, CSV download), p-value check, Replication |
| `scripts/run_statistics.py` | Saves full results to `results/` and prints a summary |
| `app.py`, `app_pages/home.py` | New page registered; phase table updated |
| `.vscode/launch.json`, `VSCODE.md` | "Run statistics (Phase 5)" configuration and command |
| `scripts/*.py` | Docstrings made raw strings to remove a harmless Python warning about Windows paths |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

No new packages.

## 7. Execution instructions

Put `bioinsight-ai-phase5.zip` in `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase5.zip -DestinationPath . -Force
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\run_statistics.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**VS Code:** Run and Debug (Ctrl+Shift+D) > "Run statistics (Phase 5)" > F5, then "Run BioInsight AI
(Streamlit)" > F5, and open **Statistical analysis**.

## 8. Expected output

- `pytest`: 94 passed.
- `run_statistics.py`: for each dataset the design, genes tested, number significant (higher and lower in
  tumour), how many also pass the robustness test, the top 5 genes, and a replication summary.
- The real numbers are **not known yet**; they come from your run. Please paste the printed summary.

## 9. Testing procedure and results

Run on 2026-12-10, Python 3.12.3:

| Check | Result |
| --- | --- |
| `python -m pytest` | 94 passed (80 earlier + 14 new) |
| p-values vs SciPy gene by gene | Paired t, Wilcoxon, Welch t and Mann–Whitney match `scipy.stats` to 1e-10 |
| BH q-values vs statsmodels | Identical; missing p-values excluded |
| Known-answer test (synthetic: 30 genes shifted +2) | Exactly those 30 found, none in the wrong direction |
| Null test (synthetic: no real differences, 2,000 genes) | About 5% raw p < 0.05, at most 5 genes q < 0.05 |
| Edge cases | Constant gene reported untestable; too few pairs and invalid alpha raise clear errors |
| Speed (synthetic, 21,655 genes x 60 pairs) | 0.42 s for all genes, both tests |
| Page (synthetic data, Chrome) | All tabs render; search, filter and dataset switch work |

All synthetic data is generated in the tests and labelled SYNTHETIC; none of it is a result.

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| `Processed data not found` | Run `scripts\preprocess.py` first |
| `Only N complete tumour/normal pairs` | Pairing failed; paste the preprocess summary into the thread |
| Page shows "has not been processed yet" | Same as above |
| Volcano plot is slow | Hardware acceleration off in the browser; it still works, just slower |

## 11. Validation checklist

- [x] Descriptive statistics (group means, fold changes, confidence intervals)
- [x] Appropriate tests for paired and unpaired designs
- [x] Distribution-free robustness check
- [x] Benjamini–Hochberg multiple-testing correction
- [x] Effect sizes
- [x] Differential expression with clear significance rule
- [x] Replication in an independent cohort
- [x] Plain-language and technical explanations on every tab
- [ ] Real results reviewed (needs your run)

## 12. Completion status

Phase 5 is complete in code and tests. Next, Phase 6 (gene expression intelligence): per-gene explorer,
heatmaps of top genes, sample clustering and a biomarker-candidate shortlist with stated criteria.

## VS Code

See [VSCODE.md](VSCODE.md).
