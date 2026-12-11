"""Glossary: every technical term used in the app, in plain language first.

Each entry: term, category, plain (for anyone), technical (for a specialist), page (where you meet it).
Keep definitions general and textbook-standard; no study results belong here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Term:
    term: str
    category: str
    plain: str
    technical: str
    page: str


BIOLOGY, DATA, STATS, ML = "Biology", "Data and processing", "Statistics", "Machine learning"
CATEGORIES = (BIOLOGY, DATA, STATS, ML)

TERMS: tuple[Term, ...] = (
    # Biology
    Term("Gene", BIOLOGY, "A section of DNA that holds the instructions for making a molecule the cell needs, "
         "usually a protein.", "A transcribed genomic locus; here identified by its official HGNC gene symbol.",
         "Gene expression explorer"),
    Term("Gene expression", BIOLOGY, "How actively a gene is being used in a cell. More activity means more copies "
         "of its message (RNA) are made.", "Steady-state mRNA abundance, measured here by microarray probe "
         "hybridisation intensity.", "Exploratory analysis"),
    Term("Gene symbol", BIOLOGY, "The short official name of a gene, such as TP53 or SPOCK2.",
         "HGNC-approved symbol taken from the platform annotation's 'Gene symbol' column.", "Data processing report"),
    Term("Tumour tissue", BIOLOGY, "A sample taken from the cancer itself.",
         "Surgically removed lung tumour tissue, as labelled in each GEO sample record.",
         "Statistical analysis"),
    Term("Normal tissue", BIOLOGY, "A sample of healthy-looking lung tissue, usually taken near the tumour from the "
         "same person.", "Adjacent non-tumour lung tissue used as the within-patient control.", "Statistical analysis"),
    Term("Lung adenocarcinoma", BIOLOGY, "The most common type of lung cancer, and the most common one in people who "
         "have never smoked.", "A non-small-cell lung cancer subtype arising from glandular epithelium.",
         "About and limitations"),
    Term("Biomarker", BIOLOGY, "A measurable sign, such as a gene's activity, that tells you something about a "
         "disease. In this app, candidates are only ideas to test, not proven biomarkers.",
         "A characteristic objectively measured as an indicator of a biological or pathogenic process; clinical "
         "use requires analytical and clinical validation.", "Gene expression explorer"),
    # Data and processing
    Term("GEO", DATA, "Gene Expression Omnibus: a free public library of gene expression studies run by the US "
         "National Center for Biotechnology Information.", "NCBI's public functional genomics repository; studies "
         "are identified by GSE accessions and platforms by GPL accessions.", "Data processing report"),
    Term("Accession (GSE / GPL)", DATA, "The ID code of a study (GSE...) or of the chip used to measure it (GPL...).",
         "GEO Series (GSE) and Platform (GPL) identifiers.", "Data processing report"),
    Term("Microarray", DATA, "A glass chip covered with tiny DNA spots that measures the activity of thousands of "
         "genes at once.", "Affymetrix oligonucleotide arrays (HG-U133 Plus 2.0 and HG-U133A) with probe-level "
         "intensities summarised per probe set.", "Data processing report"),
    Term("Probe", DATA, "One measuring spot on the chip. Several probes can measure the same gene.",
         "A probe set ID; mapped to a gene symbol through the platform annotation.", "Data processing report"),
    Term("Series matrix", DATA, "The ready-made table GEO provides with one row per probe and one column per sample.",
         "GEO's processed, tab-separated *_series_matrix.txt.gz file with sample characteristics in the header.",
         "Data processing report"),
    Term("log2 scale", DATA, "A way of writing numbers where each step of 1 means doubling. It makes big and small "
         "values easier to compare.", "Values are log2-transformed when the GEO2R rule detects raw intensities; "
         "already-logged data are left unchanged.", "Data processing report"),
    Term("Quality control (QC)", DATA, "Checks that the data are complete and sensible before any analysis.",
         "Missing values, duplicate probes, identical samples, value range, label coverage and pairing checks.",
         "Data processing report"),
    Term("Paired samples", DATA, "A tumour and a normal sample from the same person. Comparing within a person removes "
         "differences between people.", "Patients with exactly one tumour and one normal sample; analysed with "
         "paired tests.", "Statistical analysis"),
    Term("Outlier", DATA, "A sample that looks very different from the others, which may mean a technical problem.",
         "Flagged by robust z-score (median and MAD) of mean sample correlation and of within-group PCA "
         "distance; flagged, never removed automatically.", "Exploratory analysis"),
    Term("Batch effect", DATA, "Differences caused by how or when samples were processed, not by biology. Using "
         "two different chips is one example.", "Systematic non-biological variation; handled here by "
         "within-study standardisation before cross-study modelling.", "Machine learning"),
    # Statistics
    Term("Fold change", STATS, "How many times higher or lower a gene's activity is in tumour than in normal tissue.",
         "Ratio of group means on the linear scale; reported as log2 fold change.", "Statistical analysis"),
    Term("log2 fold change (log2FC)", STATS, "Fold change on the doubling scale: +1 means twice as high in tumour, "
         "-1 means half as high, 0 means no change.", "Mean paired difference (paired design) or difference of "
         "group means (unpaired) of log2 expression.", "Statistical analysis"),
    Term("p-value", STATS, "How surprising the observed difference would be if the gene truly did not change. "
         "Smaller means more surprising.", "Probability under the null hypothesis of a test statistic at least as "
         "extreme as observed.", "Statistical analysis"),
    Term("Multiple testing", STATS, "Testing thousands of genes means some will look significant by pure luck, so "
         "the p-values must be adjusted.", "Family-wise or false-discovery error inflation across m simultaneous "
         "hypotheses.", "Statistical analysis"),
    Term("False discovery rate (FDR) / q-value", STATS, "The expected share of false alarms among the genes called "
         "significant. q < 0.05 means about 5 in 100 of those genes may be false alarms.",
         "Benjamini–Hochberg adjusted p-values (scipy.stats.false_discovery_control).", "Statistical analysis"),
    Term("Paired t-test", STATS, "A test that compares tumour and normal samples from the same person.",
         "One-sample t-test on within-patient log2 differences.", "Statistical analysis"),
    Term("Welch t-test", STATS, "A test that compares two separate groups without assuming they vary by the same "
         "amount.", "Two-sample t-test with unequal variances (Welch–Satterthwaite degrees of freedom).",
         "Statistical analysis"),
    Term("Wilcoxon / Mann–Whitney test", STATS, "Checks that compare ranks instead of raw values, so a few extreme "
         "values cannot drive the result.", "Non-parametric signed-rank (paired) and rank-sum (unpaired) tests, used "
         "as robustness checks.", "Statistical analysis"),
    Term("Effect size", STATS, "How big a difference is, not just whether it exists.",
         "Cohen's d_z (paired) and Hedges' g (unpaired) with 95% confidence intervals.", "Statistical analysis"),
    Term("Volcano plot", STATS, "A chart with change size left to right and confidence bottom to top. Genes in the "
         "top corners changed a lot and reliably.", "Scatter of log2FC against -log10(q).", "Statistical analysis"),
    Term("Replication", STATS, "Seeing the same result again in a separate, independent study.",
         "Same direction of change and q below threshold in the validation dataset.", "Statistical analysis"),
    Term("Principal component analysis (PCA)", STATS, "A way to squeeze thousands of gene measurements into a few "
         "summary patterns, so samples can be drawn on a simple 2D map.", "Eigen-decomposition of the centred "
         "samples-by-genes matrix of the top-variance genes; components ranked by explained variance.",
         "Exploratory analysis"),
    Term("Hierarchical clustering", STATS, "Groups samples that look alike, without being told which is tumour or "
         "normal.", "Average-linkage agglomerative clustering on correlation distance.", "Gene expression explorer"),
    Term("Adjusted Rand index (ARI)", STATS, "A score for how well unsupervised groups match the true labels: 1 is a "
         "perfect match, 0 is no better than chance.", "Chance-corrected pair-counting agreement between two "
         "partitions.", "Gene expression explorer"),
    Term("Correlation", STATS, "How closely two sets of numbers rise and fall together, from -1 to +1.",
         "Pearson's r.", "Exploratory analysis"),
    # Machine learning
    Term("Model", ML, "A set of rules learned from examples that can label new samples.",
         "A fitted scikit-learn Pipeline (selection, scaling, classifier).", "Machine learning"),
    Term("Training and test data", ML, "The model learns from training data and is scored on test data it has never "
         "seen.", "Disjoint sample sets; the test set is never used for any fitting step.", "Machine learning"),
    Term("Cross-validation", ML, "Repeatedly splitting the data into learn and test parts, so every sample is tested "
         "once and the score is more reliable.", "Repeated StratifiedGroupKFold, grouped by patient.",
         "Machine learning"),
    Term("Data leakage", ML, "When information from the test data sneaks into training, making a model look better "
         "than it really is.", "Any fitting step (e.g. feature selection) using test-fold samples; prevented by "
         "fitting all steps inside the Pipeline per fold.", "Machine learning"),
    Term("External validation", ML, "Testing a finished model once on a completely separate study.",
         "Single evaluation of the final model on GSE10072 after all choices were fixed.", "Machine learning"),
    Term("Feature selection", ML, "Picking the most useful genes for the model to look at.",
         "SelectKBest with the ANOVA F-statistic, fitted on training folds only.", "Machine learning"),
    Term("Baseline model", ML, "A deliberately simple model that always guesses the most common answer. Any real "
         "model must beat it.", "DummyClassifier (strategy 'prior'): predicts the majority class with constant scores.",
         "Machine learning"),
    Term("Logistic regression", ML, "A simple model that adds up weighted gene values to estimate the chance a "
         "sample is tumour.", "L2-regularised logistic regression (C = 0.1).", "Machine learning"),
    Term("Support vector machine (SVM)", ML, "A model that finds the clearest dividing line between two groups.",
         "Linear SVM (LinearSVC, C = 0.01).", "Machine learning"),
    Term("Random forest", ML, "Many small decision trees that vote together.",
         "Bagged decision trees with random feature subsets (300 trees).", "Machine learning"),
    Term("ROC curve and AUC", ML, "AUC is the chance the model ranks a random tumour sample above a random normal "
         "one: 1.0 is perfect, 0.5 is guessing.", "Area under the receiver operating characteristic curve.",
         "Machine learning"),
    Term("Sensitivity", ML, "Of all tumour samples, the share the model correctly calls tumour.",
         "True positive rate, TP / (TP + FN).", "Machine learning"),
    Term("Specificity", ML, "Of all normal samples, the share the model correctly calls normal.",
         "True negative rate, TN / (TN + FP).", "Machine learning"),
    Term("Balanced accuracy", ML, "The average of sensitivity and specificity, fair when one group is larger.",
         "(TPR + TNR) / 2.", "Machine learning"),
    Term("Confusion matrix", ML, "A small table counting correct and wrong calls for each group.",
         "2x2 table of true vs predicted labels.", "Machine learning"),
    Term("Feature importance", ML, "How much each gene contributed to the model's decisions. It shows what the model "
         "uses, not what causes cancer.", "Standardised linear coefficients or impurity-based importances.",
         "Machine learning"),
    Term("Shuffled-label check", ML, "Training on randomly mixed-up labels. An honest method should then score about "
         "0.5, like guessing.", "Permutation-style negative control comparing the honest pipeline with selection "
         "before cross-validation.", "Machine learning"),
    Term("Grounded statement", ML, "A sentence whose every number can be traced to the results.",
         "Every numeric token matches an evidence value at the displayed precision (interpret.ungrounded_numbers).",
         "AI interpretation"),
)


def search(query: str = "", categories: tuple[str, ...] | list[str] | None = None) -> list[Term]:
    """Terms whose name or definitions contain the query (case-insensitive), in the chosen categories."""
    q = query.strip().lower()
    cats = set(categories) if categories else set(CATEGORIES)
    return [t for t in TERMS if t.category in cats and
            (not q or q in t.term.lower() or q in t.plain.lower() or q in t.technical.lower())]
