"""Gene-level exploration: single-gene profiles, heatmaps, sample clustering and a
transparent biomarker-candidate shortlist.

Important scientific guard rails (also shown in the app):
  * Clustering samples on genes that were chosen BECAUSE they differ between tumour and
    normal is circular: the groups will separate by construction. The default clustering
    therefore uses the most variable genes, chosen without labels.
  * Single-gene AUCs computed on the same data used to find the gene are optimistic.
    The external AUC in the validation dataset is the honest number.
  * A 'candidate' is a hypothesis for laboratory follow-up, never a diagnostic marker.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, leaves_list, linkage
from scipy.spatial.distance import pdist
from sklearn.metrics import adjusted_rand_score, roc_auc_score

from bioinsight.analysis.eda import top_variance_genes
from bioinsight.analysis.stats import complete_pairs
from bioinsight.data.labels import NORMAL, TUMOUR


def find_genes(index: pd.Index, query: str, limit: int = 50) -> list[str]:
    """Exact match first, then genes starting with the query, then genes containing it."""
    q = query.strip().upper()
    if not q:
        return []
    upper = index.str.upper()
    exact = list(index[upper == q])
    starts = sorted(index[upper.str.startswith(q) & (upper != q)])
    contains = sorted(index[upper.str.contains(q, regex=False) & ~upper.str.startswith(q)])
    return (exact + starts + contains)[:limit]


def gene_profile(genes: pd.DataFrame, samples: pd.DataFrame, gene: str) -> pd.DataFrame:
    if gene not in genes.index:
        raise KeyError(f"Gene '{gene}' is not in this dataset.")
    out = samples[["label", "patient_id"]].copy()
    out["expression"] = genes.loc[gene, out.index].astype(float)
    return out


def paired_consistency(genes: pd.DataFrame, samples: pd.DataFrame) -> pd.Series:
    """Share of patients whose tumour sample changes in the same direction as the average change."""
    pairs = complete_pairs(samples)
    if pairs.empty:
        return pd.Series(np.nan, index=genes.index)
    d = genes[pairs["tumour"]].to_numpy(float) - genes[pairs["normal"]].to_numpy(float)
    direction = np.sign(np.nanmean(d, axis=1))[:, None]
    return pd.Series(np.nanmean(np.sign(d) == direction, axis=1), index=genes.index, name="paired_consistency")


def single_gene_auc(genes: pd.DataFrame, samples: pd.DataFrame) -> pd.Series:
    """AUC of each gene alone at separating tumour from normal (0.5 = no better than chance).

    Direction-free: max(AUC, 1 - AUC), so a gene that is lower in tumour also scores high.
    Computed with ranks for all genes at once (Mann-Whitney U / (n1 * n2)).
    """
    y = (samples.loc[genes.columns, "label"] == TUMOUR).to_numpy()
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        raise ValueError("Both groups are needed to compute AUC.")
    ranks = genes.rank(axis=1).to_numpy(float)
    u = ranks[:, y].sum(axis=1) - n1 * (n1 + 1) / 2
    auc = u / (n1 * n0)
    return pd.Series(np.maximum(auc, 1 - auc), index=genes.index, name="auc")


def zscore_rows(matrix: pd.DataFrame) -> pd.DataFrame:
    sd = matrix.std(axis=1, ddof=1).replace(0, np.nan)
    return matrix.sub(matrix.mean(axis=1), axis=0).div(sd, axis=0)


@dataclass
class HeatmapData:
    z: pd.DataFrame           # genes x samples, row z-scores, clustered order
    gene_source: str


def clustered_heatmap(genes: pd.DataFrame, gene_list: list[str], gene_source: str) -> HeatmapData:
    sub = genes.loc[[g for g in gene_list if g in genes.index]].dropna()
    if len(sub) < 2:
        raise ValueError("At least two genes are needed for a heatmap.")
    z = zscore_rows(sub).dropna()
    row_order = leaves_list(linkage(pdist(z.to_numpy(), "correlation"), "average"))
    col_order = leaves_list(linkage(pdist(z.T.to_numpy(), "euclidean"), "average"))
    return HeatmapData(z.iloc[row_order, col_order], gene_source)


@dataclass
class ClusterResult:
    order: list[str]
    clusters: pd.Series         # sample -> cluster number (1..k)
    crosstab: pd.DataFrame      # cluster x label counts
    adjusted_rand: float        # agreement with tumour/normal labels (0 = chance, 1 = perfect)
    n_genes: int


def cluster_samples(genes: pd.DataFrame, samples: pd.DataFrame, n_genes: int = 1000, k: int = 2,
                    gene_list: list[str] | None = None) -> ClusterResult:
    """Average-linkage hierarchical clustering of samples on correlation distance."""
    sub = genes.loc[gene_list] if gene_list is not None else top_variance_genes(genes, n_genes)
    sub = sub.dropna()
    x = sub.T.to_numpy(float)
    x = x - x.mean(axis=0)
    tree = linkage(pdist(x, "correlation"), "average")
    clusters = pd.Series(fcluster(tree, t=k, criterion="maxclust"), index=sub.columns, name="cluster")
    labels = samples.loc[sub.columns, "label"]
    return ClusterResult(
        order=list(sub.columns[leaves_list(tree)]),
        clusters=clusters,
        crosstab=pd.crosstab(clusters, labels),
        adjusted_rand=float(adjusted_rand_score(labels, clusters)),
        n_genes=int(len(sub)),
    )


@dataclass(frozen=True)
class CandidateCriteria:
    alpha: float = 0.05
    min_abs_log2fc: float = 1.0
    min_paired_consistency: float = 0.9
    require_robust: bool = True
    require_replication: bool = True


def candidate_table(primary_de: pd.DataFrame, primary_genes: pd.DataFrame, primary_samples: pd.DataFrame,
                    validation_de: pd.DataFrame | None, validation_genes: pd.DataFrame | None,
                    validation_samples: pd.DataFrame | None, criteria: CandidateCriteria) -> pd.DataFrame:
    """Score every significant primary gene against explicit, documented criteria."""
    sig = primary_de[(primary_de["q_value"] < criteria.alpha)
                     & (primary_de["log2_fold_change"].abs() >= criteria.min_abs_log2fc)].copy()
    if sig.empty:
        return sig.assign(criteria_met=[], is_candidate=[])
    sub = primary_genes.loc[sig.index]
    sig["paired_consistency"] = paired_consistency(sub, primary_samples)
    sig["auc_primary"] = single_gene_auc(sub, primary_samples)
    checks = {
        "c_significant": pd.Series(True, index=sig.index),
        "c_robust": sig["robust_q_value"] < criteria.alpha,
        "c_consistent": sig["paired_consistency"] >= criteria.min_paired_consistency,
    }
    if validation_de is not None and validation_genes is not None:
        shared = sig.index.intersection(validation_de.index)
        v = validation_de.reindex(sig.index)
        sig["log2fc_validation"] = v["log2_fold_change"]
        sig["q_validation"] = v["q_value"]
        auc_v = single_gene_auc(validation_genes.loc[shared], validation_samples)
        sig["auc_validation"] = auc_v.reindex(sig.index)
        checks["c_replicated"] = (np.sign(v["log2_fold_change"]) == np.sign(sig["log2_fold_change"])) & \
                                 (v["q_value"] < criteria.alpha)
    else:
        sig["log2fc_validation"] = np.nan
        sig["q_validation"] = np.nan
        sig["auc_validation"] = np.nan
        checks["c_replicated"] = pd.Series(False, index=sig.index)
    for name, values in checks.items():
        sig[name] = values.fillna(False).astype(bool)
    required = ["c_significant", "c_consistent"]
    if criteria.require_robust:
        required.append("c_robust")
    if criteria.require_replication:
        required.append("c_replicated")
    sig["criteria_met"] = sig[list(checks)].sum(axis=1)
    sig["is_candidate"] = sig[required].all(axis=1)
    sig["on_validation_chip"] = sig.index.isin(validation_de.index) if validation_de is not None else False
    keep = ["call", "log2_fold_change", "q_value", "robust_q_value", "paired_consistency", "auc_primary",
            "log2fc_validation", "q_validation", "auc_validation", "on_validation_chip", *checks,
            "criteria_met", "is_candidate"]
    out = sig[keep]
    return out.sort_values(["is_candidate", "auc_validation", "auc_primary"], ascending=[False, False, False])
