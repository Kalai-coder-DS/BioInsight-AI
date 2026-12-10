# Phase 4: Exploratory Data Analysis

Status: **complete, awaiting approval** (2026-12-09)

## Phase 3 verification (from your run on 2026-12-09)

| Dataset | Samples | Pairs | Probes | Mapped probes | Genes | log2 applied | Missing |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GSE19804 | 120 (60 Tumour, 60 Normal) | 60 complete | 54,613 annotated (54,675 on GPL570 minus 62 controls) | 42,976 | 21,655 | No (already log2) | 0 |
| GSE10072 | 107 (58 Tumour, 49 Normal) | 33 complete, 25 tumour-only, 16 normal-only | 22,283 (full HG-U133A) | 19,810 | 12,548 | No (range 3.67 to 15.2) | 0 |

Sample and class counts match the original publications (Lu et al. 2010; Landi et al. 2008).
GSE10072 pairing uses the first number in each sample title and has not been checked against the
study's patient records; it is not needed, because GSE10072 is only an external test set.

## 1. Phase objective

Look at the processed data before any hypothesis testing: group sizes, expression distributions,
missing values, unusual samples, overall similarity between samples, and whether tumour and normal
tissue differ in their overall expression profile. Every view gets a plain-language explanation.

## 2. Technical explanation

| Analysis | Method | Why this method |
| --- | --- | --- |
| Sample distribution | Counts and shares per label; patients with both samples | Decides which tests are fair in Phase 5 |
| Expression distribution | Per-sample quartile boxes (whiskers at 1st and 99th percentiles); per-group histogram on 80 shared bins | Shows whether samples were normalised consistently |
| Missing values | Counts per gene and sample | Confirms the Phase 3 result in the app |
| Outliers | Two robust signals: mean correlation with all other samples, and distance from the group centre in PC1 to PC3; flagged when robust z is beyond 3 | Robust z (median and MAD) is not distorted by the outliers it is looking for; within-group distance avoids flagging samples just for being tumour |
| PCA | Most variable genes (default 1,000, chosen without labels), genes centred, optional scaling | Standard first look at high-dimensional expression data |
| Paired view | Lines from each patient's normal to tumour sample; share of patients that move the same way on PC1 | Uses the paired design that makes GSE19804 strong |
| Sample similarity | Pearson correlation over the most variable genes, ordered by average-linkage clustering (distance 1 − r), group strip on top | Reveals blocks, batches and swapped samples |

**Leakage safeguards:** all EDA is descriptive. The most-variable-gene lists are chosen without labels
and are used only for pictures. Nothing here feeds gene selection for Phase 5 tests or Phase 7 models;
PCA for modelling, if used, will be fitted inside each training fold.

**Accessible colours:** Normal and Tumour colours were checked with a colour-vision-deficiency
validator against both the light and dark backgrounds (all checks pass), and Normal is drawn as
circles and Tumour as diamonds so colour is never the only cue.

## 3. Folder structure changes

```text
bioinsight-ai/
├── app_pages/                 RENAMED from pages/ (see note below)
│   └── eda.py                 NEW
├── src/bioinsight/analysis/   NEW
│   ├── __init__.py
│   └── eda.py
├── src/bioinsight/ui/charts.py   NEW
└── tests/test_eda.py, tests/test_pages_with_data.py   NEW
```

**Why `pages/` became `app_pages/`:** Streamlit treats a folder named `pages` as its older automatic
page list. When a page URL was opened directly, that older mode took over and showed raw file names
in the sidebar. Renaming the folder fixes it. **Delete the old `pages` folder** in your copy after
extracting this ZIP, or the problem comes back.

## 4. Files created or modified

| File | Change |
| --- | --- |
| `src/bioinsight/analysis/eda.py` | Class and sample summaries, missing values, histograms, top-variance genes, PCA, clustered correlation, robust outlier table, paired PC shifts |
| `src/bioinsight/ui/charts.py` | Plotly builders with the validated palette, light and dark variants, hover tooltips |
| `app_pages/eda.py` | Exploratory analysis page: KPI cards and five tabs, each with a "What am I looking at?" panel |
| `app.py` | Registers the page under "Analysis"; page folder renamed |
| `src/bioinsight/config.py` | Optional `BIOINSIGHT_CONFIG` variable so tests can run pages on synthetic data in a temporary folder |
| `docs/phase_reports/VSCODE.md` | Commands now call `.\.venv\Scripts\python.exe` directly |
| `config.yaml`, `pyproject.toml`, `__init__.py` | Version 0.4.0 |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

No new packages.

## 7. Execution instructions (Windows, PowerShell or VS Code terminal)

Move `bioinsight-ai-phase4.zip` into `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase4.zip -DestinationPath . -Force
Remove-Item -Recurse -Force .\bioinsight-ai\pages
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Your `.venv`, `data\raw` and `data\processed` folders are kept; nothing needs to be downloaded again.

**In VS Code:** File > Open Folder > `bioinsight-ai`, then Run and Debug (Ctrl+Shift+D) >
"Run BioInsight AI (Streamlit)" > F5. Open **Exploratory analysis** in the sidebar.

## 8. Expected output

- `pytest`: 80 passed.
- Sidebar: Home, Data processing report, **Exploratory analysis**, About and limitations.
- Exploratory analysis page: four KPI cards (for GSE19804: 120 samples, 21,655 genes, 0 missing) and
  five tabs: Samples, Expression distributions, Quality and outliers, PCA, Sample similarity.

The actual PCA pattern, outlier flags and correlation range for the real data are not known yet:
they will appear when you run the page. Please send screenshots of the PCA, Quality and outliers,
and Sample similarity tabs so the interpretation text can be checked against the real result.

## 9. Testing procedure and results

Run on 2026-12-09, Python 3.12.3:

| Check | Result |
| --- | --- |
| `python -m pytest` | 80 passed (65 earlier + 15 new) |
| EDA unit tests (synthetic data with a known built-in group difference) | Quantiles ordered; missing counts; histograms sum to 1; top-variance genes are exactly the genes built to vary; PCA separates the built-in groups; components capped by sample count; correlation symmetric and clustered by group; a scrambled sample is flagged; clean data gives no correlation flags; one pair shift per complete pair |
| Page tests on synthetic processed data in a temporary folder | EDA, Data processing and Home pages render without errors; switching dataset and scaling genes works |
| Speed (synthetic, GSE19804-sized: 21,655 genes x 120 samples) | PCA + outlier table + correlation in 0.33 s |
| Visual check in Chrome (synthetic data) | Charts render; sidebar navigation correct after the folder rename |

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| Sidebar shows file names (app, eda, home) instead of page titles | The old `pages` folder still exists: `Remove-Item -Recurse -Force .\pages` |
| `No module named bioinsight.analysis` | `.\.venv\Scripts\python.exe -m pip install -e .` |
| Page says the dataset has not been processed | Run `.\.venv\Scripts\python.exe scripts\preprocess.py` |
| `streamlit` is not recognised | Use `.\.venv\Scripts\python.exe -m streamlit run app.py` |
| Charts look wrong after switching to dark mode | Reload the page (charts pick their colours when drawn) |

## 11. Validation checklist

- [x] Sample distribution with pairing counts
- [x] Expression distributions per sample and per group
- [x] Missing-value analysis
- [x] Outlier analysis with two robust, documented signals; nothing removed automatically
- [x] Correlation analysis (clustered sample similarity)
- [x] Biological group comparison (PCA with paired view, group distributions)
- [x] Interactive charts with plain-language and technical explanations
- [x] No label-informed choices that could leak into later phases
- [ ] Interpretation checked against your real-data screenshots

## 12. Completion status

Phase 4 code is complete and tested. Next is Phase 5: paired statistical testing of every gene
(tumour vs normal), fold changes, Benjamini–Hochberg correction, and a volcano plot.

## VS Code

See [VSCODE.md](VSCODE.md). All commands use `.\.venv\Scripts\python.exe` so the right Python is used.
