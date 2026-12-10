# Phase 8: AI-Powered Interpretation

Status: **complete, awaiting approval and your real-data run** (2026-12-10)

## 1. Phase objective

Turn the results of Phases 4 to 7 into short, plain-language statements that a non-biologist can
read, while making it impossible for the app to state a number that is not in the results. Each
statement must show the numbers it rests on and the page where they can be checked. An AI model
may optionally reword the text, but it is off by default, never needed, and its output must pass
the same number check.

## 2. Technical explanation

| Step | Choice | Why |
| --- | --- | --- |
| Engine | Rule-based templates in `interpret.py`, filled from the same functions the analysis pages use | Works offline, gives the same answer every time, and can be tested |
| Statement types | **Finding** (what the data show), **hypothesis** (an idea to test), **caveat** (a limit on what we can claim) | Keeps conclusions, ideas and limits clearly separate |
| Evidence | Every statement stores the exact numbers it used, and names the page and tab to check them | Nothing is taken on trust |
| Number check | A checker finds every number in a sentence and confirms it matches an evidence value at the rounding shown; whole numbers must match a count exactly; digits inside names (GSE19804, PC1, SPOCK2) are ignored | Stops invented or mis-copied figures |
| Wording rules | "very strong / strong / moderate / weak" follow fixed AUC bands (0.9 / 0.8 / 0.7); the leakage verdict and the up/down summary change with the numbers | No hand-written conclusions |
| Model choice for the summary | The best model is the one with the highest cross-validation AUC, never the best external score | Picking on the external test would be leakage |
| Statements covered | Dataset sizes, PCA separation, number of changed genes and direction, top genes, replication, biomarker candidates, CV and external model scores, the leakage check, three standard caveats, and a one-gene summary on demand | Covers every analysis page |
| Optional AI rewording | Claude (`claude-opus-5-5`) through the official `anthropic` SDK; off in `config.yaml`; server-side fallback enabled for refusals; low effort | Style option only |
| What the AI receives | Only the findings (titles, sentences, evidence numbers). No raw data, no sample IDs | Privacy and safety |
| AI safeguards | Refusals, cut-off answers and API errors give a clear message; any AI text with a number not in the evidence is rejected; accepted text is labelled AI-generated | The AI can never add facts |
| API key | Read at call time from `BIOINSIGHT_LLM_API_KEY`, `ANTHROPIC_API_KEY` or `.streamlit/secrets.toml`; never stored, logged or shown | Keys stay out of Git |

## 3. Folder structure changes

```text
src/bioinsight/analysis/interpret.py   NEW
src/bioinsight/llm.py                  NEW
app_pages/interpretation.py            NEW
scripts/interpret.py                   NEW
tests/test_interpret.py                NEW
requirements-llm.txt                   NEW (optional)
results/interpretation.md, results/interpretation_findings.json   created by the script (not committed)
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `src/bioinsight/analysis/interpret.py` | Finding type, number checker, all statement templates, one-gene summary, `build_findings`, Markdown report |
| `src/bioinsight/llm.py` | Optional Claude rewording with number check, refusal and error handling, key lookup |
| `app_pages/interpretation.py` | AI interpretation page: Summary, Hypotheses, Caveats and limits, Ask about a gene, AI rewording (optional), How this works; plain/technical toggle; Markdown and JSON downloads |
| `scripts/interpret.py` | Prints the summary and writes the report files |
| `app.py` | New "Insights" section in the sidebar |
| `app_pages/home.py`, `README.md` | Phase 8 marked complete; optional AI setup explained |
| `tests/test_app_smoke.py`, `tests/test_pages_with_data.py` | New page and script tested |
| `.vscode/launch.json`, `VSCODE.md` | "Write interpretation report (Phase 8)" configuration and command |
| `config.yaml`, `pyproject.toml`, `__init__.py` | Version 0.8.0 |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

No new required packages. Only if you want the optional AI rewording:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-llm.txt
```

This installs `anthropic==2.19.0` (checked on PyPI on 2026-12-10). The rest of the app does not need it.

## 7. Execution instructions

Put `bioinsight-ai-phase8.zip` in `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase8.zip -DestinationPath . -Force
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\interpret.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open **Insights > AI interpretation** in the sidebar.

**VS Code:** Run and Debug > "Write interpretation report (Phase 8)" > F5, then "Run BioInsight AI (Streamlit)" > F5.

**Optional AI rewording** (needs an Anthropic API key from console.anthropic.com):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-llm.txt
$env:BIOINSIGHT_LLM_API_KEY = "your-key"
```

Set `llm: enabled: true` in `config.yaml`, start the app from the same terminal, and press
"Reword with AI". Never put the key in a file that Git tracks.

## 8. Expected output

- `pytest`: 144 passed.
- `interpret.py`: about 13 statements, ending with `Number check: PASSED`, and two saved files in `results/`.
  Model statements appear only after `train_models.py` has been run.
- The real wording is **not known yet**; it depends on your real results. Please paste the printed summary.

## 9. Testing procedure and results

Run on 2026-12-10, Python 3.12.3:

| Check | Result |
| --- | --- |
| `python -m pytest` | 144 passed (118 earlier + 26 new) |
| Number checker accepts correctly rounded figures | Passed (rounded decimals, percentages, scientific notation, thousands separators) |
| Number checker catches invented figures | Passed (wrong count, wrong AUC, wrong percentage, wrong q-value, true/false not counted as 1) |
| Every template sentence on synthetic data | All numbers traced to evidence |
| Best model chosen by CV, not by external score | Passed |
| Leakage wording changes when the check looks wrong | Passed |
| AI rewording, using a fake client (no network) | Grounded text accepted; invented numbers rejected; refusal and cut-off handled; errors become messages; only findings sent; key never shown |
| Page | Six tabs, gene lookup, unknown gene warning, AI button disabled by default, model findings appear after training |
| Script | Writes the report and passes the number check |

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| "Both datasets must be processed first" | Run `scripts\preprocess.py` |
| No model statements | Run `scripts\train_models.py` or use the Machine learning page, then reload |
| "Reword with AI" is greyed out | It is off by default. Install `requirements-llm.txt` and set `llm: enabled: true` |
| "The API key was not accepted" | Check the key; set it in the same terminal that starts the app |
| "Rejected: the AI text contains numbers..." | Working as designed; the rule-based text stays. Press the button again for a new attempt |

## 11. Validation checklist

- [x] Plain-language summaries of every analysis
- [x] Every statement linked to its numbers and source page
- [x] Findings, hypotheses and caveats kept apart
- [x] No invented numbers (automatic check, tested)
- [x] Works fully offline; AI optional and off by default
- [x] API key handled safely, never stored
- [ ] Real-data wording reviewed (needs your run)

## 12. Completion status

Phase 8 is complete. Next, Phase 9 (interactive dashboard development): a polished overview
dashboard, glossary, and a downloadable report page.

## VS Code

See [VSCODE.md](VSCODE.md).
