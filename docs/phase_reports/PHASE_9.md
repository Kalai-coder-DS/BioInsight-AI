# Phase 9: Interactive Dashboard Development

Status: **complete, awaiting approval and your real-data run** (2026-12-10)

## 1. Phase objective

Make the app easy to use from the first screen. The Home page becomes a results dashboard that
shows the headline numbers, the next step to run, and a guided tour of the pages. A glossary
explains every technical word, and a report page builds one printable document to share.

## 2. Technical explanation

| Part | What it does | How |
| --- | --- | --- |
| Home dashboard | Four headline cards (samples, genes changed, agreement with the second study, model AUC on the new study), key messages, workflow status with the next command, guided tour, build progress | Headline numbers come from the number-checked findings of Phase 8, so they always match the detailed pages |
| Shared results loader | One cached function feeds Home, AI interpretation and Report | `ui/results.py`; the cache key includes file times, so new results refresh it |
| Workflow status | Shows which of the five steps have been run and prints the exact command for the next one | `dashboard.py` checks for each step's output files; no Streamlit inside, so it is easy to test |
| Glossary | 50 terms in four groups (biology, data, statistics, machine learning), searchable and filterable, with a plain meaning, a technical meaning and the page where the term appears; CSV download | `glossary.py`; definitions are general, with no study results |
| Report builder | Choose sections, preview, download as HTML (printable to PDF from the browser) or Markdown | `report.py`; text comes from the checked findings, tables are copied from the results, everything is HTML-escaped |
| Navigation | New sidebar items: Insights > Report, Reference > Glossary | `app.py` |
| Safe page links | Links work in the app and fall back to plain text when a page runs alone in tests | `theme.nav_link` |

Report sections: key messages, datasets, methods, findings/hypotheses/caveats, top changed genes
(up to 15 each way), biomarker candidates (up to 20), model performance (cross-validation and external
test), reproducibility (version, Python, thresholds, time).

## 3. Folder structure changes

```text
src/bioinsight/dashboard.py        NEW
src/bioinsight/glossary.py         NEW
src/bioinsight/report.py           NEW
src/bioinsight/ui/results.py       NEW
app_pages/glossary.py              NEW
app_pages/report.py                NEW
tests/test_dashboard.py            NEW
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `app_pages/home.py` | Rewritten as the results dashboard |
| `app_pages/interpretation.py` | Uses the shared results loader |
| `app.py` | Report and Glossary pages added to the sidebar |
| `src/bioinsight/ui/theme.py` | `nav_link` helper |
| `tests/test_app_smoke.py`, `tests/test_pages_with_data.py` | New pages, dashboard, report and glossary interactions tested |
| `README.md`, `config.yaml`, `pyproject.toml`, `__init__.py` | Phase 9 status, version 0.9.0 |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

No new packages.

## 7. Execution instructions

Put `bioinsight-ai-phase9.zip` in `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase9.zip -DestinationPath . -Force
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**VS Code:** Run and Debug > "Run BioInsight AI (Streamlit)" > F5.

To make a PDF: Report page > "Download report (HTML, printable)" > open the file in your browser >
Ctrl+P > Save as PDF.

## 8. Expected output

- `pytest`: 161 passed.
- Home shows your real headline numbers (for example the 21,655 genes tested and 1,176 significant genes
  from Phase 5) and "Every step has been run" once the five steps are done.
- The report preview and downloaded file look the same.

## 9. Testing procedure and results

Run on 2026-12-10, Python 3.12.3:

| Check | Result |
| --- | --- |
| `python -m pytest` | 161 passed (144 earlier + 17 new) |
| Workflow status | Starts at "Download", moves forward as each output file appears, handles a broken manifest |
| Glossary | 50 unique, complete entries; search and category filter; no result-like numbers |
| Report | All sections present in HTML and Markdown; text identical to the checked findings; only chosen sections; HTML-escaped (script tags neutralised); top-gene table matches the statistics |
| Pages | Home with and without data, Glossary search, Report section picker and warning, full app navigation |
| Visual check | Home, Glossary and Report screenshots reviewed in the browser on synthetic data |

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| Home says "No results yet" | Run `download_data.py` then `preprocess.py` |
| A workflow step stays "To do" | Run the command shown under "Next step" |
| Report says models are not trained | Train on the Machine learning page, then reload |
| Old numbers after a re-run | Reload the page; results refresh when files change |

## 11. Validation checklist

- [x] Dashboard overview with headline results
- [x] Guided navigation that answers "where do I go next?"
- [x] Plain-language glossary for every technical term
- [x] Shareable, printable report
- [x] All numbers come from one shared, checked source
- [ ] Real-data dashboard reviewed (needs your run)

## 12. Completion status

Phase 9 is complete. Next, Phase 10 (testing and quality assurance): a full QA pass, edge-case
and performance tests on real-size data, accessibility review, and a test report.

## VS Code

See [VSCODE.md](VSCODE.md).
