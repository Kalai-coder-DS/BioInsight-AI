"""Gene-by-gene differential expression: Tumour vs Normal.

Design choices (explained in the app and the Phase 5 report):
  * Paired data (GSE19804, one tumour + one normal per patient): paired t-test on the
    per-patient differences, Wilcoxon signed-rank test as a distribution-free check,
    effect size Cohen's d_z = mean difference / SD of differences.
  * Unpaired data (GSE10072, pairing not verified): Welch's t-test (no equal-variance
    assumption), Mann-Whitney U as the distribution-free check, effect size Hedges' g.
  * log2 fold change = mean log2 expression in Tumour minus mean in Normal
    (for paired data this equals the mean of the per-patient differences).
  * Multiple testing: Benjamini-Hochberg false discovery rate (q-values) over all
    genes that could be tested. A gene is called significant only if q < alpha AND
    |log2 fold change| >= the minimum effect in config.yaml.
All tests are vectorised across genes, so 20,000+ genes take about a second.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy import stats

from bioinsight.data.labels import NORMAL, TUMOUR

UP, DOWN, NS = "Higher in tumour", "Lower in tumour", "Not significant"


class StatsError(ValueError):
    """Raised when the data cannot support the requested test."""


@dataclass
class DEResult:
    table: pd.DataFrame
    design: str            # "paired" or "unpaired"
    test: str
    robustness_test: str
    effect_size: str
    n_normal: int
    n_tumour: int
    n_pairs: int
    genes_tested: int
    genes_untestable: int
    alpha: float
    min_abs_log2fc: float

    def summary(self) -> dict:
        t = self.table
        meta = {k: v for k, v in asdict(self).items() if k != "table"}
        meta.update({
            "significant": int(t["significant"].sum()),
            "higher_in_tumour": int((t["call"] == UP).sum()),
            "lower_in_tumour": int((t["call"] == DOWN).sum()),
            "q_below_alpha_any_effect": int((t["q_value"] < self.alpha).sum()),
            "robust_significant": int((t["significant"] & (t["robust_q_value"] < self.alpha)).sum()),
        })
        return meta


def bh_qvalues(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values; NaN p-values stay NaN and are not counted."""
    p = np.asarray(p, dtype=float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    if ok.any():
        q[ok] = stats.false_discovery_control(p[ok], method="bh")
    return q


def complete_pairs(samples: pd.DataFrame) -> pd.DataFrame:
    """One row per patient with exactly one Normal and one Tumour sample: columns normal, tumour."""
    s = samples.dropna(subset=["patient_id"])
    counts = s.groupby(["patient_id", "label"]).size().unstack(fill_value=0)
    for lab in (NORMAL, TUMOUR):
        if lab not in counts:
            counts[lab] = 0
    good = counts.index[(counts[NORMAL] == 1) & (counts[TUMOUR] == 1)]
    s = s[s["patient_id"].isin(good)]
    pairs = s.reset_index().pivot(index="patient_id", columns="label", values="sample_id")
    return pairs.rename(columns={NORMAL: "normal", TUMOUR: "tumour"})[["normal", "tumour"]].sort_index()


def _calls(log2fc: np.ndarray, q: np.ndarray, alpha: float, min_fc: float) -> tuple[np.ndarray, np.ndarray]:
    sig = (q < alpha) & (np.abs(log2fc) >= min_fc)
    call = np.where(sig & (log2fc > 0), UP, np.where(sig & (log2fc < 0), DOWN, NS))
    return sig, call


def _quiet(fn):
    """Constant genes give 0/0 in effect sizes; they are set to NaN on purpose, so silence the warning."""
    import functools

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with np.errstate(divide="ignore", invalid="ignore"):
            return fn(*args, **kwargs)
    return wrapper


@_quiet
def paired_de(genes: pd.DataFrame, samples: pd.DataFrame, alpha: float, min_abs_log2fc: float,
              min_pairs: int = 3) -> DEResult:
    pairs = complete_pairs(samples)
    if len(pairs) < min_pairs:
        raise StatsError(f"Only {len(pairs)} complete tumour/normal pairs; a paired test needs at least {min_pairs}.")
    n_arr = genes[pairs["normal"]].to_numpy(dtype=float)
    t_arr = genes[pairs["tumour"]].to_numpy(dtype=float)
    d = t_arr - n_arr                                         # genes x patients
    n = np.sum(np.isfinite(d), axis=1)
    mean_d = np.nanmean(d, axis=1)
    sd_d = np.nanstd(d, axis=1, ddof=1)
    testable = (n >= min_pairs) & (sd_d > 0)

    t_stat = np.full(len(genes), np.nan)
    p = np.full(len(genes), np.nan)
    w_p = np.full(len(genes), np.nan)
    if testable.any():
        res = stats.ttest_rel(t_arr[testable], n_arr[testable], axis=1, nan_policy="omit")
        t_stat[testable], p[testable] = np.asarray(res.statistic), np.asarray(res.pvalue)
        w = stats.wilcoxon(d[testable], axis=1, nan_policy="omit", zero_method="wilcox")
        w_p[testable] = np.asarray(w.pvalue)
    se = sd_d / np.sqrt(n)
    tcrit = stats.t.ppf(0.975, np.maximum(n - 1, 1))
    q = bh_qvalues(p)
    sig, call = _calls(mean_d, q, alpha, min_abs_log2fc)
    table = pd.DataFrame({
        "mean_normal": np.nanmean(n_arr, axis=1),
        "mean_tumour": np.nanmean(t_arr, axis=1),
        "log2_fold_change": mean_d,
        "fold_change": np.power(2.0, mean_d),
        "ci95_low": mean_d - tcrit * se,
        "ci95_high": mean_d + tcrit * se,
        "effect_size": np.where(sd_d > 0, mean_d / sd_d, np.nan),
        "t_statistic": t_stat,
        "p_value": p,
        "q_value": q,
        "robust_p_value": w_p,
        "robust_q_value": bh_qvalues(w_p),
        "n": n,
        "significant": sig,
        "call": call,
    }, index=genes.index)
    return DEResult(_finish(table), "paired", "Paired t-test", "Wilcoxon signed-rank", "Cohen's d_z",
                    int(len(pairs)), int(len(pairs)), int(len(pairs)), int(testable.sum()),
                    int((~testable).sum()), alpha, min_abs_log2fc)


@_quiet
def unpaired_de(genes: pd.DataFrame, samples: pd.DataFrame, alpha: float, min_abs_log2fc: float,
                min_per_group: int = 3) -> DEResult:
    normal_ids = samples.index[samples["label"] == NORMAL]
    tumour_ids = samples.index[samples["label"] == TUMOUR]
    if min(len(normal_ids), len(tumour_ids)) < min_per_group:
        raise StatsError(f"Need at least {min_per_group} samples per group.")
    a = genes[tumour_ids].to_numpy(dtype=float)
    b = genes[normal_ids].to_numpy(dtype=float)
    na, nb = np.sum(np.isfinite(a), axis=1), np.sum(np.isfinite(b), axis=1)
    ma, mb = np.nanmean(a, axis=1), np.nanmean(b, axis=1)
    va, vb = np.nanvar(a, axis=1, ddof=1), np.nanvar(b, axis=1, ddof=1)
    testable = (na >= min_per_group) & (nb >= min_per_group) & ((va + vb) > 0)

    t_stat = np.full(len(genes), np.nan)
    p = np.full(len(genes), np.nan)
    u_p = np.full(len(genes), np.nan)
    if testable.any():
        res = stats.ttest_ind(a[testable], b[testable], axis=1, equal_var=False, nan_policy="omit")
        t_stat[testable], p[testable] = np.asarray(res.statistic), np.asarray(res.pvalue)
        u = stats.mannwhitneyu(a[testable], b[testable], axis=1, alternative="two-sided", nan_policy="omit")
        u_p[testable] = np.asarray(u.pvalue)
    diff = ma - mb
    se = np.sqrt(va / na + vb / nb)
    df = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    tcrit = stats.t.ppf(0.975, np.where(np.isfinite(df) & (df > 0), df, 1))
    pooled = np.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
    correction = 1 - 3 / (4 * (na + nb) - 9)                 # small-sample correction (Hedges)
    q = bh_qvalues(p)
    sig, call = _calls(diff, q, alpha, min_abs_log2fc)
    table = pd.DataFrame({
        "mean_normal": mb,
        "mean_tumour": ma,
        "log2_fold_change": diff,
        "fold_change": np.power(2.0, diff),
        "ci95_low": diff - tcrit * se,
        "ci95_high": diff + tcrit * se,
        "effect_size": np.where(pooled > 0, diff / pooled * correction, np.nan),
        "t_statistic": t_stat,
        "p_value": p,
        "q_value": q,
        "robust_p_value": u_p,
        "robust_q_value": bh_qvalues(u_p),
        "n": na + nb,
        "significant": sig,
        "call": call,
    }, index=genes.index)
    return DEResult(_finish(table), "unpaired", "Welch's t-test", "Mann-Whitney U", "Hedges' g",
                    int(len(normal_ids)), int(len(tumour_ids)), 0, int(testable.sum()),
                    int((~testable).sum()), alpha, min_abs_log2fc)


def _finish(table: pd.DataFrame) -> pd.DataFrame:
    table.index.name = "gene_symbol"
    table["neg_log10_p"] = -np.log10(table["p_value"].clip(lower=1e-300))
    return table.sort_values(["q_value", "p_value"], na_position="last")


def run_de(genes: pd.DataFrame, samples: pd.DataFrame, *, paired: bool, alpha: float,
           min_abs_log2fc: float) -> DEResult:
    if not 0 < alpha < 1:
        raise StatsError("alpha must be between 0 and 1.")
    fn = paired_de if paired else unpaired_de
    return fn(genes, samples, alpha, min_abs_log2fc)


def replication(primary: pd.DataFrame, validation: pd.DataFrame, alpha: float) -> dict:
    """How many genes significant in the primary dataset behave the same way in the validation set.

    Only genes measured in both datasets can be compared. 'Replicated' = same direction and
    validation q < alpha. This is a check of consistency, not proof of a biomarker.
    """
    sig = primary[primary["significant"]]
    shared = sig.index.intersection(validation.index)
    v = validation.loc[shared]
    same_dir = np.sign(v["log2_fold_change"]) == np.sign(sig.loc[shared, "log2_fold_change"])
    replicated = same_dir & (v["q_value"] < alpha)
    corr = float(np.corrcoef(sig.loc[shared, "log2_fold_change"], v["log2_fold_change"])[0, 1]) \
        if len(shared) > 2 else float("nan")
    detail = pd.DataFrame({
        "log2fc_primary": sig.loc[shared, "log2_fold_change"],
        "log2fc_validation": v["log2_fold_change"],
        "q_validation": v["q_value"],
        "same_direction": same_dir,
        "replicated": replicated,
    })
    return {
        "significant_in_primary": int(len(sig)),
        "measured_in_validation": int(len(shared)),
        "same_direction": int(same_dir.sum()),
        "replicated": int(replicated.sum()),
        "fold_change_correlation": corr,
        "detail": detail.sort_values("log2fc_primary", key=np.abs, ascending=False),
    }
