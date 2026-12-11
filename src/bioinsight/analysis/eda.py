"""Exploratory data analysis on a genes x samples log2 expression table.

Everything here is descriptive. Nothing is used to choose genes for the statistical
tests (Phase 5) or the models (Phase 7), so EDA cannot leak information into them.
Top-variance genes are chosen without looking at labels and only for visualisation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.spatial.distance import squareform
from sklearn.decomposition import PCA

ROBUST_Z_CUTOFF = 3.0
MAD_TO_SD = 1.4826  # makes the median absolute deviation comparable to a standard deviation


def class_summary(samples: pd.DataFrame) -> pd.DataFrame:
    """Number and share of samples per label."""
    counts = samples["label"].value_counts().rename_axis("label").reset_index(name="samples")
    counts["share"] = counts["samples"] / counts["samples"].sum()
    return counts


def pair_counts(samples: pd.DataFrame) -> tuple[int, int]:
    """(patients, patients with exactly one Tumour and one Normal sample).

    Counted with a cross-table of plain strings, so it does not depend on the label column's
    dtype (string, categorical or object). Same rule as the pairing check in preprocessing.
    """
    s = samples.dropna(subset=["patient_id"])
    if s.empty:
        return 0, 0
    table = pd.crosstab(s["patient_id"].astype(str), s["label"].astype(str))
    normal = table["Normal"] if "Normal" in table else pd.Series(0, index=table.index)
    tumour = table["Tumour"] if "Tumour" in table else pd.Series(0, index=table.index)
    return int(len(table)), int(((normal == 1) & (tumour == 1)).sum())


def sample_summary(genes: pd.DataFrame, samples: pd.DataFrame) -> pd.DataFrame:
    """Per-sample distribution statistics (rows = samples)."""
    values = genes.to_numpy(dtype=float)
    q = np.nanpercentile(values, [1, 25, 50, 75, 99], axis=0)
    out = pd.DataFrame({
        "p01": q[0], "q1": q[1], "median": q[2], "q3": q[3], "p99": q[4],
        "mean": np.nanmean(values, axis=0), "sd": np.nanstd(values, axis=0, ddof=1),
        "missing": np.isnan(values).sum(axis=0),
    }, index=genes.columns)
    out.index.name = "sample_id"
    return out.join(samples[["label", "patient_id"]], how="left")


def missing_summary(genes: pd.DataFrame) -> dict[str, int | float]:
    missing = genes.isna()
    return {
        "total_values": int(genes.size),
        "missing_values": int(missing.sum().sum()),
        "missing_fraction": float(missing.to_numpy().mean()),
        "genes_with_missing": int(missing.any(axis=1).sum()),
        "samples_with_missing": int(missing.any(axis=0).sum()),
    }


def group_histograms(genes: pd.DataFrame, samples: pd.DataFrame, bins: int = 80) -> pd.DataFrame:
    """Share of expression values in each bin, per group, on shared bins (long format)."""
    finite = genes.to_numpy(dtype=float)
    lo, hi = np.nanmin(finite), np.nanmax(finite)
    edges = np.linspace(lo, hi, bins + 1)
    centres = (edges[:-1] + edges[1:]) / 2
    rows = []
    for label, ids in samples.groupby("label").groups.items():
        vals = genes[list(ids)].to_numpy(dtype=float).ravel()
        vals = vals[np.isfinite(vals)]
        counts, _ = np.histogram(vals, bins=edges)
        share = counts / counts.sum() if counts.sum() else counts
        rows.append(pd.DataFrame({"label": label, "expression": centres, "share": share}))
    return pd.concat(rows, ignore_index=True)


def top_variance_genes(genes: pd.DataFrame, n: int) -> pd.DataFrame:
    """The n genes whose expression varies most across ALL samples (labels not used)."""
    if n <= 0:
        raise ValueError("n must be positive")
    variances = genes.var(axis=1, ddof=1, skipna=True)
    keep = variances.sort_values(ascending=False).index[: min(n, len(variances))]
    return genes.loc[keep]


@dataclass
class PCAResult:
    scores: pd.DataFrame            # samples x PCs (+ label, patient_id)
    explained: pd.Series            # share of variance per PC
    n_genes: int


def run_pca(genes: pd.DataFrame, samples: pd.DataFrame, n_genes: int = 1000, n_components: int = 5,
            scale: bool = False) -> PCAResult:
    """PCA of samples using the most variable genes; genes are centred (and optionally scaled)."""
    sub = top_variance_genes(genes, n_genes).dropna(axis=0)
    x = sub.T.to_numpy(dtype=float)                   # samples x genes
    x = x - x.mean(axis=0)
    if scale:
        sd = x.std(axis=0, ddof=1)
        x = x / np.where(sd > 0, sd, 1.0)
    k = int(min(n_components, x.shape[0] - 1, x.shape[1]))
    pca = PCA(n_components=k, svd_solver="full")
    scores = pca.fit_transform(x)
    cols = [f"PC{i + 1}" for i in range(k)]
    frame = pd.DataFrame(scores, index=sub.columns, columns=cols)
    frame.index.name = "sample_id"
    frame = frame.join(samples[["label", "patient_id"]], how="left")
    return PCAResult(scores=frame, explained=pd.Series(pca.explained_variance_ratio_, index=cols),
                     n_genes=sub.shape[0])


def sample_correlation(genes: pd.DataFrame, n_genes: int | None = 2000) -> pd.DataFrame:
    """Pearson correlation between samples, ordered by average-linkage clustering."""
    sub = top_variance_genes(genes, n_genes) if n_genes else genes
    corr = sub.dropna(axis=0).corr(method="pearson")
    dist = np.clip(1.0 - corr.to_numpy(), 0.0, None)
    np.fill_diagonal(dist, 0.0)
    order = leaves_list(linkage(squareform(dist, checks=False), method="average"))
    return corr.iloc[order, order]


def robust_z(values: pd.Series) -> pd.Series:
    med = values.median()
    mad = (values - med).abs().median() * MAD_TO_SD
    if mad == 0 or np.isnan(mad):
        return pd.Series(0.0, index=values.index)
    return (values - med) / mad


def outlier_table(genes: pd.DataFrame, samples: pd.DataFrame, pca: PCAResult,
                  n_genes: int = 2000) -> pd.DataFrame:
    """Flag samples that look unlike the others, using two independent signals.

    1. Mean correlation with all other samples (low = unusual profile).
    2. Distance from the centre in the first PCs, measured within the sample's own group,
       because tumour and normal are expected to sit apart.
    A flag means 'look at this sample', not 'remove it'.
    """
    corr = sample_correlation(genes, n_genes)
    arr = corr.to_numpy(copy=True)
    np.fill_diagonal(arr, np.nan)          # ignore each sample's correlation with itself
    mean_corr = pd.Series(np.nanmean(arr, axis=1), index=corr.index)

    pcs = [c for c in pca.scores.columns if c.startswith("PC")][:3]
    dist = pd.Series(index=pca.scores.index, dtype=float)
    for _, idx in pca.scores.groupby("label").groups.items():
        block = pca.scores.loc[idx, pcs]
        centre = block.median()
        dist.loc[idx] = np.sqrt(((block - centre) ** 2).sum(axis=1))

    out = pd.DataFrame({"mean_correlation": mean_corr, "pca_distance": dist})
    out["z_correlation"] = robust_z(out["mean_correlation"])
    out["z_distance"] = pca.scores.groupby("label").apply(
        lambda g: robust_z(out.loc[g.index, "pca_distance"]), include_groups=False
    ).droplevel(0).reindex(out.index)
    out["flag_correlation"] = out["z_correlation"] < -ROBUST_Z_CUTOFF
    out["flag_pca"] = out["z_distance"] > ROBUST_Z_CUTOFF
    out["flagged"] = out["flag_correlation"] | out["flag_pca"]
    out = out.join(samples[["label", "patient_id"]], how="left")
    out.index.name = "sample_id"
    return out.sort_values(["flagged", "z_correlation"], ascending=[False, True])


def pair_shift(pca: PCAResult) -> pd.DataFrame:
    """For each complete tumour/normal pair, the movement from normal to tumour on PC1 and PC2."""
    s = pca.scores.dropna(subset=["patient_id"])
    counts = s.groupby(["patient_id", "label"]).size().unstack(fill_value=0)
    complete = counts.index[(counts.get("Tumour", 0) == 1) & (counts.get("Normal", 0) == 1)]
    rows = []
    for pid in complete:
        t = s[(s["patient_id"] == pid) & (s["label"] == "Tumour")].iloc[0]
        n = s[(s["patient_id"] == pid) & (s["label"] == "Normal")].iloc[0]
        rows.append({"patient_id": pid, "d_PC1": t["PC1"] - n["PC1"], "d_PC2": t["PC2"] - n["PC2"]})
    return pd.DataFrame(rows, columns=["patient_id", "d_PC1", "d_PC2"])
