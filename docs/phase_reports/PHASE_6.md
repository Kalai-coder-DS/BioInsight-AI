# Phase 6: Gene Expression Intelligence

Status: **complete, awaiting approval** (2026-12-10)

## Phase 5 result on your data (from your screenshot, 2026-12-10)

GSE19804, paired t-test with Benjamini–Hochberg correction: 21,655 genes tested; 1,176 significant
(q < 0.05 and |log2 FC| ≥ 1), of which 377 are higher and 799 lower in tumour tissue.

## 1. Phase objective

Move from "which genes differ" to understanding them: look at any single gene patient by patient,
see patterns across many genes, test whether samples group by tissue type without being told the
labels, and build a transparent shortlist of biomarker candidates with every criterion visible.

## 2. Technical explanation

| Feature | Method | Scientific guard rail |
| --- | --- | --- |
| Gene lookup | Every sample's value, box per group, lines joining each patient's two samples; fold change, q-value, share of patients changing in the same direction; link to the official NCBI Gene record | Background comes from NCBI, never generated text |
| Heatmap | Row z-scores; rows clustered by correlation distance, columns by Euclidean distance (average linkage); group strip on top | Colours are blue/amber, deliberately different from the teal/red group colours; the page says that significant-gene heatmaps separate by design |
| Sample clustering | Hierarchical clustering into k clusters, compared with real labels using the adjusted Rand index | Default uses the 1,000 most variable genes chosen **without labels**; the significant-gene option is labelled circular |
| Biomarker candidates | A gene must pass every required check: (1) q < 0.05 and abs(log2FC) ≥ 1; (2) Wilcoxon q < 0.05; (3) same direction in ≥ 90% of patients; (4) same direction and q < 0.05 in GSE10072 | Primary AUC is labelled optimistic (same data used to select the gene); the external AUC in GSE10072 is the honest measure; candidates are called hypotheses, not markers |

Single-gene AUC is computed for all genes at once from ranks (Mann–Whitney U / n1·n2) and is
direction-free (max of AUC and 1 − AUC). Tests check it against scikit-learn's `roc_auc_score`.

## 3. Folder structure changes

```text
src/bioinsight/analysis/genes.py   NEW
app_pages/gene_explorer.py         NEW
tests/test_genes.py                NEW
```

## 4. Files created or modified

| File | Change |
| --- | --- |
| `src/bioinsight/analysis/genes.py` | Gene search, profiles, paired consistency, vectorised AUC, clustered heatmap data, sample clustering, candidate scoring |
| `src/bioinsight/ui/charts.py` | Single-gene plot and z-score heatmap |
| `app_pages/gene_explorer.py` | Gene expression explorer page: Gene lookup, Top-gene heatmap, Sample clustering, Biomarker candidates (adjustable criteria, CSV download) |
| `app.py`, `app_pages/home.py` | Page registered; phase table updated |
| `tests/test_pages_with_data.py` | Page tests for the explorer (search, unknown gene, circular option) |

## 5. Complete code

All files in the ZIP are complete.

## 6. Installation requirements

No new packages.

## 7. Execution instructions

Put `bioinsight-ai-phase6.zip` in `C:\Users\Kalai\Downloads\working_area`, then:

```powershell
cd C:\Users\Kalai\Downloads\working_area
Expand-Archive -Path .\bioinsight-ai-phase6.zip -DestinationPath . -Force
cd .\bioinsight-ai
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**VS Code:** Run and Debug > "Run BioInsight AI (Streamlit)" > F5, then open **Gene expression explorer**.

## 8. Expected output

- `pytest`: 105 passed.
- Gene expression explorer with four tabs. The gene lookup opens on the most significant gene.
- How many candidates pass all four checks on the real data is not known yet; it will show on the
  Biomarker candidates tab.

## 9. Testing procedure and results

Run on 2026-12-10, Python 3.12.3:

| Check | Result |
| --- | --- |
| `python -m pytest` | 105 passed (94 earlier + 11 new) |
| Gene search | Exact match first, then prefix, then contains; blank query returns nothing |
| AUC | Matches scikit-learn; a reversed gene gets the same AUC; all values ≥ 0.5 |
| Heatmap | Rows have mean 0 and SD 1; fewer than two genes raises a clear error |
| Clustering (synthetic) | Strong built-in effect: agreement > 0.9; no effect: agreement < 0.3 |
| Candidates (synthetic) | Genes missing from the validation chip are never candidates; with no effect in the validation data almost nothing passes |
| Page tests | Renders; search, unknown gene and circular option work |
| Speed (synthetic, real dataset sizes) | Candidate table and clustering in 0.56 s |

## 10. Common errors and solutions

| Problem | Fix |
| --- | --- |
| "No gene matching ..." | Check the symbol spelling; genes whose probes match several genes were removed in Phase 3 |
| "is not measured on the GSE10072 chip" | That gene is only on the larger GSE19804 chip |
| Candidate table empty | Loosen "Patients agreeing" or turn off a required check; the page shows how many genes were checked |
| `No module named bioinsight.analysis.genes` | `.\.venv\Scripts\python.exe -m pip install -e .` |

## 11. Validation checklist

- [x] Gene expression profiling and gene-level exploration
- [x] Expression pattern comparison (heatmaps)
- [x] Sample similarity analysis (clustering vs labels)
- [x] Potential biomarker candidate exploration with explicit criteria
- [x] Biological limitations stated on every tab
- [ ] Real candidate list reviewed (needs your screenshot)

## 12. Completion status

Phase 6 is complete. Next, Phase 7 (machine learning): baseline and simple models, patient-grouped
cross-validation, feature selection inside each fold, external test on GSE10072, saved models.

## VS Code

See [VSCODE.md](VSCODE.md).
