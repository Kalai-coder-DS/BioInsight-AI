# BioInsight AI: Methods

This page describes every analysis step, the reason for each choice and the references behind it.
All thresholds come from `config.yaml`. The random seed is 42 everywhere.

## 1. Data

| | Primary | Validation |
|---|---|---|
| GEO accession | GSE19804 (Lu et al., 2010) | GSE10072 (Landi et al., 2008) |
| Platform | Affymetrix HG-U133 Plus 2.0 (GPL570) | Affymetrix HG-U133A (GPL96) |
| Tissue | Non-small cell lung cancer and paired adjacent normal lung | Lung adenocarcinoma and non-tumour lung |
| Population | Never-smoking women, Taiwan | EAGLE study, Italy |
| Design | Paired (one tumour + one normal per patient) | Treated as unpaired (pairing not verified) |

Data come from NCBI GEO (Barrett et al., 2013) as series-matrix files. Every download is stored
with a SHA-256 checksum.

## 2. Preprocessing

- **Labels:** sample text is searched with regular expressions. The normal pattern is checked first,
  so phrases like "adjacent non-tumour" are never read as tumour. The patient ID is the first number
  in the sample title.
- **Log scale:** the GEO2R rule is applied: log2 is taken only if the 99th percentile is above 100,
  or the range is above 50 with a positive 25th percentile.
- **Probe filtering:** Affymetrix `AFFX-` control probes are removed, as are probes missing in more
  than 20% of samples.
- **Probe to gene:** when several probes map to one gene, the probe with the highest mean expression
  is kept ("max mean").
- **Quality checks:** duplicate (identical) samples are reported; samples are flagged as possible
  outliers using low mean correlation with others and a large distance from their own group centre
  in PCA space (robust z-scores based on the median absolute deviation). Flags mean "look at this
  sample", not "remove it".

## 3. Exploratory analysis

- **PCA** on the 1,000 most variable genes, centred, 5 components.
- **Sample correlation** heatmap on the 2,000 most variable genes.
- **Hierarchical clustering:** average linkage on correlation distance; agreement with the true
  labels is measured with the adjusted Rand index.

## 4. Differential expression

| | Paired data (GSE19804) | Unpaired data (GSE10072) |
|---|---|---|
| Main test | Paired t-test on per-patient differences | Welch's t-test (no equal-variance assumption) |
| Distribution-free check | Wilcoxon signed-rank test | Mann–Whitney U test |
| Effect size | Cohen's d_z | Hedges' g |

- **log2 fold change** = mean log2 expression in tumour minus mean in normal.
- **Multiple testing:** Benjamini–Hochberg false discovery rate (Benjamini & Hochberg, 1995) over
  all testable genes.
- **Significance call:** q < 0.05 **and** |log2 fold change| ≥ 1 (at least a two-fold change).
  Using both avoids calling tiny but statistically detectable changes.
- **Why paired:** each patient is their own control, which removes person-to-person variation and
  gives more power with the same number of samples.

## 5. Replication and candidate genes

- **Replication:** a gene significant in GSE19804 counts as replicated if it is measured in
  GSE10072, changes in the same direction and has q < 0.05 there. The correlation of fold changes
  is also reported. This is a consistency check on a different population and chip, not proof of a
  biomarker.
- **Candidate genes** must meet all of these documented criteria:
  1. significant (q < 0.05 and |log2FC| ≥ 1),
  2. also significant in the distribution-free test,
  3. the same direction in at least 90% of patients (paired consistency),
  4. replicated in GSE10072.
  Single-gene AUCs in both datasets are shown for context.

## 6. Machine learning

**Question:** can gene expression tell tumour from normal tissue in patients the model has never
seen, and on a different microarray platform?

**Features.** Only genes measured on both chips are used. Each sample is rank-transformed on its own
(within-sample percentiles), then each gene is standardised within its own dataset. This step uses
no labels, so it cannot leak label information, and it aligns the two platforms.

**Models** (each is a scikit-learn Pipeline: `SelectKBest(f_classif, k=100)` → `StandardScaler` →
model):

| Model | Settings |
|---|---|
| Baseline | Majority class (the score any model must beat) |
| Logistic regression | L2, C = 0.1 |
| Linear SVM | C = 0.01 |
| Random forest | 300 trees, min_samples_leaf = 2 |

**Evaluation.**

- **Patient-grouped cross-validation:** `StratifiedGroupKFold`, 5 folds, repeated 3 times. A
  patient's tumour and normal samples are always in the same fold, so a model cannot score well by
  recognising the person.
- **Selection inside the folds:** gene selection and scaling are part of the Pipeline, so they are
  fitted on the training part of each fold only. Selecting genes on all data first is a well-known
  source of over-optimistic results (Ambroise & McLachlan, 2002; Varma & Simon, 2006).
- **Shuffled-label check:** the same cross-validation with randomly permuted labels. The honest
  pipeline should score near AUC 0.5. For teaching, the classic mistake (selecting genes before
  cross-validation) is run on the same shuffled labels to show how it scores above 0.5 on noise.
- **External test:** final models are trained on all of GSE19804 and tested **once** on GSE10072,
  after every choice was fixed.
- **Metrics:** ROC AUC, accuracy, balanced accuracy, sensitivity, specificity and F1, plus ROC
  curves and confusion matrices.

## 7. Interpretation

Findings are produced by fixed rules from the saved results. Each finding is labelled as a
*finding*, a *hypothesis* or a *caveat* and carries the exact numbers it is based on. A grounding
check compares every number in the text with that evidence: whole numbers must match exactly and
decimals must match at the shown precision.

The optional AI rewording (Claude, off by default) only rephrases these findings. If the rewritten
text contains any number that is not in the evidence, it is rejected and the rule-based text is kept.

## 8. Limitations

- Microarray data measure RNA, not protein, and only for probes on the chip.
- GSE19804 contains only never-smoking Taiwanese women, so results may not generalise.
- Pairing in GSE10072 was not verified, so the weaker unpaired test is used there.
- Adjacent "normal" tissue may already carry some field changes.
- Statistical association is not causation, and none of this is a clinical test.

## References

1. Lu T-P, et al. (2010). Identification of a novel biomarker, SEMA5A, for non-small cell lung
   carcinoma in nonsmoking women. *Cancer Epidemiol Biomarkers Prev* 19(10):2590–2597. (GSE19804)
2. Landi MT, et al. (2008). Gene expression signature of cigarette smoking and its role in lung
   adenocarcinoma development and survival. *PLoS ONE* 3(2):e1651. (GSE10072)
3. Barrett T, et al. (2013). NCBI GEO: archive for functional genomics data sets—update.
   *Nucleic Acids Res* 41(D1):D991–D995.
4. Benjamini Y, Hochberg Y (1995). Controlling the false discovery rate: a practical and powerful
   approach to multiple testing. *J R Stat Soc B* 57(1):289–300.
5. Ambroise C, McLachlan GJ (2002). Selection bias in gene extraction on the basis of microarray
   gene-expression data. *PNAS* 99(10):6562–6566.
6. Varma S, Simon R (2006). Bias in error estimation when using cross-validation for model
   selection. *BMC Bioinformatics* 7:91.
7. Pedregosa F, et al. (2011). Scikit-learn: machine learning in Python. *JMLR* 12:2825–2830.
