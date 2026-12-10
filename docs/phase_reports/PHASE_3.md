# Phase 3: Data Acquisition and Processing

Status: **code complete and tested; waiting for the first real-data run on your laptop** (2026-12-08)

## 1. Phase objective

Download GSE19804 (primary) and GSE10072 (validation) from NCBI GEO, parse sample metadata and
probe identifiers, label every sample Tumour or Normal, match tumour/normal pairs by patient,
check data quality, and save clean gene-level tables with a quality report. Every step must be
reproducible and must stop with a clear message if the data does not look as expected.

## 2. Technical explanation

| Step | What happens | Why |
| --- | --- | --- |
| Download | Files are streamed to `data/raw/`, saved via a temporary `.part` file, and recorded in `manifest.json` with URL, size, SHA-256 checksum and time | Reproducible and auditable; an interrupted download never leaves a broken file; files are never downloaded twice |
| Parse series matrix | Reads `!Series_` study lines, `!Sample_` lines (one value per sample) and the probe x sample table | This is GEO's standard processed-data format |
| Metadata | `characteristics_ch1` cells such as `tissue: normal lung` become columns (`char_tissue`) | Makes labels and clinical fields searchable |
| Duplicates | Duplicate probe IDs and sample IDs are checked; samples with identical values are flagged | Duplicates silently bias statistics |
| log2 check | Uses NCBI GEO2R's rule: apply log2 only if the 99th percentile > 100, or range > 50 with 25th percentile > 0 | Expression data must be on log scale for t-tests and fold changes; never log twice |
| Missing values | Probes missing in more than 20% of samples are removed; nothing is imputed here | Imputation must happen inside model training folds later, or it leaks information |
| Probe to gene | Probes with exactly one gene symbol are kept; probes with no symbol or several (`A /// B`) and AFFX control probes are dropped | A probe that measures several genes cannot be attributed to one |
| Several probes per gene | Keep the probe with the highest mean expression across all samples | A common, label-free rule: it never looks at tumour/normal, so it cannot inflate results |
| Labels | Regex rules in `config.yaml` search title, source and characteristics; "normal" is checked first so "non-tumor" or "adjacent normal" is never read as tumour; every sample must match or the script stops and lists it | No silent guessing |
| Pairing | The first number in the sample title is the patient ID; the script reports complete pairs, unpaired samples and conflicts | Paired tests (Phase 5) and patient-grouped cross-validation (Phase 7) depend on it |

**No label leakage:** every cleaning step is unsupervised. A test proves it: swapping the tumour and
normal labels produces an identical gene table.

## 3. Folder structure changes

```text
bioinsight-ai/
├── .vscode/                     NEW  settings.json, launch.json, extensions.json
├── app_pages/data_processing.py     NEW  Data processing report page
├── scripts/download_data.py     NEW
├── scripts/preprocess.py        NEW
├── src/bioinsight/data/         NEW
│   ├── __init__.py
│   ├── download.py
│   ├── geo_parser.py
│   ├── annotation.py
│   ├── labels.py
│   ├── preprocess.py
│   └── store.py
├── tests/__init__.py, conftest.py, test_geo_parser.py, test_annotation.py,
│   test_labels.py, test_preprocess.py, test_download.py      NEW
└── docs/phase_reports/PHASE_3.md, VSCODE.md                  NEW
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `config.yaml` | Added annotation URLs (GEO `.annot.gz` file with a fallback), label rules, preprocessing and download settings; version 0.3.0 |
| `src/bioinsight/config.py` | Validates the new settings (regex patterns compile, thresholds in range) |
| `src/bioinsight/data/*.py` | New download, parsing, annotation, labelling, preprocessing and cached-loading modules |
| `scripts/download_data.py`, `scripts/preprocess.py` | Command-line tools with clear `[ OK ]` / `[FAIL]` output and exit codes |
| `app_pages/data_processing.py` | Shows counts, every cleaning step, warnings, the labelled sample table and file checksums; friendly empty state before data exists |
| `app_pages/home.py`, `app.py` | Home card and phase table read the real QC report; new page registered |
| `.gitignore` | VS Code project settings are now kept in Git |
| `tests/*` | 31 new tests |

## 5. Complete code

All files in the ZIP are complete. Small synthetic files used by the tests are generated inside
`tests/conftest.py` and are clearly labelled SYNTHETIC; they are never used as results.

## 6. Installation requirements

No new packages. If you already set up Phase 2, just reinstall the package so the new modules are found:

```powershell
pip install -e .
```

## 7. Execution instructions

In the VS Code terminal (see `docs/phase_reports/VSCODE.md` for full setup):

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e .
python -m pytest
python scripts\download_data.py
python scripts\preprocess.py
streamlit run app.py
```

Or press F5 with the "Download GEO data (Phase 3)" and then "Preprocess data (Phase 3)" configurations.

## 8. Expected output

- `download_data.py`: two `[ OK ]` lines per dataset (series matrix and annotation) with sizes and checksums.
- `preprocess.py`: a summary per dataset. Expected from the publications (to be confirmed by this run):
  GSE19804 = 120 samples, 60 Tumour and 60 Normal, 60 complete pairs; GSE10072 = 107 samples,
  58 Tumour and 49 Normal.
- The app gains a **Data processing report** page; the Home card changes to "Data processed: Yes".

These counts have **not yet been confirmed on the real files**: this build environment cannot reach
NCBI (its network blocks the host). The first run on your laptop is the real verification.

## 9. Testing procedure and results

Run on 2026-12-08, Python 3.12.3:

| Check | Result |
| --- | --- |
| `python -m pytest` | 65 passed (34 from Phase 2 + 31 new) |
| Parser | Plain and gzip files, characteristics, missing and non-numeric values, truncated file, wrong file type, sample-count mismatch |
| Annotation | Multi-gene, empty and control probes; both GEO header styles; missing column |
| Labels | "non-tumor" read as Normal; unlabelled sample stops with its ID; pairing counts and conflicts |
| Preprocessing | log2 rule both ways, missing-value filter, probe collapse, wrong accession, single class, identical samples, label-swap leakage test |
| Download | Checksum and manifest, reuse of verified copy, HTML "browser check" page rejected, retries, fallback source |
| Performance (synthetic, GPL570-sized: 54,675 probes x 120 samples) | Full pipeline 8.1 s, peak memory 544 MB |
| Data processing page with processed synthetic data (in a throwaway copy) | Rendered with no errors |
| Real GEO download from this environment | Not possible: NCBI blocked by the build network (403) |

## 10. Common errors and solutions

| Message | Fix |
| --- | --- |
| `[FAIL] Could not download ... after 3 attempts` | Check your internet; run again. Finished files are skipped |
| `returned a web page instead of a data file` | NCBI showed a browser check; wait a minute and run again, or download the file in your browser into `data/raw/` with the same name |
| `Raw files not found` | Run `python scripts\download_data.py` first |
| `match neither the tumour nor the normal pattern` | Paste the listed samples into the thread; the label rule in `config.yaml` will be adjusted |
| `Pairing incomplete` warning | Paste the summary into the thread; `patient_id_pattern` may need adjusting before Phase 5 |
| `ModuleNotFoundError: bioinsight.data` | Run `pip install -e .` again |
| `is truncated` | The download was cut off; run `python scripts\download_data.py --force` |

## 11. Validation checklist

- [x] Download is resumable, checksummed and recorded in a manifest
- [x] Parser validates structure and fails with clear messages
- [x] log2 applied only when needed (GEO2R rule)
- [x] Missing values and duplicates counted and handled without imputation
- [x] Probe-to-gene mapping excludes ambiguous and control probes
- [x] Every sample must receive a label; pairing reported
- [x] Preprocessing proven label-independent (no leakage)
- [x] App page shows the report, with an empty state before data exists
- [ ] Real GSE19804 and GSE10072 counts confirmed (needs your run)

## 12. Completion status

Code complete and tested. Phase 3 is fully complete once your `preprocess.py` summary confirms the
real sample counts and labels.
