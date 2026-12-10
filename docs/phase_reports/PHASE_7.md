# Phase 7: Machine Learning

Status: **complete, awaiting approval and your real-data run** (2026-12-10)

## 1. Phase objective

Train models that label a tissue sample as tumour or normal from gene expression, evaluate them
honestly on patients they have never seen (patient-grouped cross-validation) and on a completely
separate study (GSE10072), prove the evaluation has no leakage, explain which genes the models use,
and save the models so they reload and score identically.

## 2. Technical explanation

| Step | Choice | Why |
| --- | --- | --- |
| Target | Tumour (1) vs normal (0) | Supported by both datasets' labels |
| Features | Genes measured on both chips; each sample rank-transformed on its own, then each gene z-scored within its own study; genes whose rank never varies are dropped | Aligns two different microarrays without using labels |
| Why the study step cannot leak | A per-gene shift and scale changes nothing for the F-test gene selection, the standardised linear models or the random forest; a test proves cross-validation results are identical with and without it | Interview-ready argument |
| Gene selection | Top 100 genes by ANOVA F-test, inside the Pipeline | Re-fitted on each training fold only |
| Baseline | Always predicts the more common class | Any useful model must beat it |
| Models | Logistic regression (L2, C = 0.1), linear SVM (C = 0.01), random forest (300 trees, min leaf 2) | Light, CPU-only, interpretable; suited to 120 samples |
| Cross-validation | 3 repeats x 5-fold StratifiedGroupKFold, grouped by patient | A patient's tumour and normal samples are never split across train and test |
| External test | Final models trained on all of GSE19804, applied once to GSE10072 | The strongest, untouched check |
| Leakage check | Labels shuffled at random 3 times: our pipeline vs the classic mistake of selecting genes on all samples first | Ours should be near AUC 0.5; the mistake scores high on pure noise |
| Metrics | ROC AUC, accuracy, balanced accuracy, sensitivity, specificity, F1; mean ± SD across folds | Balanced accuracy is fair when groups differ in size (GSE10072: 58 vs 49) |
| Interpretation | Linear weights (with direction), forest importances, and how often each gene was selected across folds | Stability matters more than one ranking |
| Saving | `models/*.joblib` with the model, gene list, preprocessing description and library versions | Reloads and predicts identically (tested) |

## 3. Folder structure changes

```text
src/bioinsight/analysis/ml.py      NEW
app_pages/machine_learning.py      NEW
scripts/train_models.py            NEW
tests/test_ml.py                   NEW
models/*.joblib, results/ml_*      created by training (not committed)
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `src/bioinsight/analysis/ml.py` | Feature building, model pipelines, grouped CV, shuffled-label check, external test, importances, save/load, prediction |
| `src/bioinsight/ui/charts.py` | Per-fold metric dots, ROC curves, confusion matrix, importance bars |
| `app_pages/machine_learning.py` | Machine learning page: Goal and method, Cross-validation, External test, Leakage check, Important genes, Saved models; "Train models now" button with progress |
| `scripts/train_models.py` | Terminal training with a printed summary |
| `.vscode/launch.json`, `VSCODE.md` | "Train models (Phase 7)" configuration and command |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

No new packages (scikit-learn and joblib were already pinned).

## 7. Execution instructions

Put `bioinsight-ai-phase7.zip` in `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase7.zip -DestinationPath . -Force
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\train_models.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**VS Code:** Run and Debug > "Train models (Phase 7)" > F5, then "Run BioInsight AI (Streamlit)" > F5.
You can also train from the Machine learning page with the "Train models now" button.

## 8. Expected output

- `pytest`: 118 passed (training tests take about 25 seconds).
- `train_models.py`: a table of cross-validation and external scores for the four models, the
  shuffled-label check, and four saved model files. Expect training to take about half a minute
  to a couple of minutes on your laptop.
- The real scores are **not known yet**. Very high scores are likely, because tumour and normal
  tissue differ strongly; the page says so. Please paste the printed summary.

## 9. Testing procedure and results

Run on 2026-12-10, Python 3.12.3:

| Check | Result |
| --- | --- |
| `python -m pytest` | 118 passed (105 earlier + 13 new) |
| No patient on both sides of any split | Checked in a test and inside the code on every fold |
| Study standardisation cannot leak | CV results identical with and without it |
| Models vs baseline (synthetic data with a built-in effect, external set on a shifted scale) | Models AUC > 0.9 in CV; balanced accuracy > 0.9 externally; baseline exactly 0.5 |
| Shuffled labels | Honest pipeline near chance; leaky pipeline above 0.8 on pure noise |
| Selection stability | Built-in genes dominate the most frequently selected genes |
| Save and reload | Identical predictions for all four models; foreign files rejected |
| Error handling | Too few shared genes, missing genes, too few samples to score: clear messages |
| Page | Train button works; all six tabs render |
| Speed (synthetic, real dataset sizes) | 26 s for full training, 15 CV folds, the leakage check and saving |

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| `is not processed` | Run `scripts\preprocess.py` first |
| Training is slow | Close other heavy programs; the random forest uses all CPU cores |
| `No module named bioinsight.analysis.ml` | `.\.venv\Scripts\python.exe -m pip install -e .` |
| Page still shows old results after retraining | Press "Retrain models" on the Saved models tab, or restart the app |

## 11. Validation checklist

- [x] Prediction target defined
- [x] Suitable, lightweight algorithms with a baseline
- [x] Patient-grouped cross-validation, repeated
- [x] Data leakage prevented and demonstrated with a shuffled-label check
- [x] External validation on an independent study
- [x] Feature importance with careful explanation and stability
- [x] Models saved and reloaded with identical predictions
- [ ] Real scores reviewed (needs your run)

## 12. Completion status

Phase 7 is complete. Next, Phase 8 (AI-powered interpretation): evidence-linked plain-language
summaries generated from the saved results, with an optional, off-by-default LLM.

## VS Code

See [VSCODE.md](VSCODE.md).
