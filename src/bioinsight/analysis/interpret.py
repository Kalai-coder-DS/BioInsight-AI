"""Evidence-linked interpretation: turn saved results into plain-language findings.

Design rules (each one is tested):
  1. Rule-based and offline. Every sentence comes from a template filled with numbers taken
     from the analysis results. No language model is needed for this module.
  2. Evidence travels with the words. Each Finding carries the exact numbers it used and the
     page where you can check them.
  3. No invented numbers. ``ungrounded_numbers`` lists every figure in a text that does not
     match a number in the evidence. Templates are checked with it in the tests, and the
     optional AI rewording (bioinsight.llm) is rejected if it fails the same check.
  4. Three kinds of statement are kept apart: a *finding* (what the data show), a *hypothesis*
     (an idea worth testing, never a conclusion) and a *caveat* (a limit on what we can claim).
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from bioinsight.data.labels import TUMOUR

FINDING, HYPOTHESIS, CAVEAT = "finding", "hypothesis", "caveat"
KINDS = (FINDING, HYPOTHESIS, CAVEAT)


@dataclass
class Finding:
    id: str
    kind: str                      # finding | hypothesis | caveat
    title: str
    text: str                      # plain language
    technical: str                 # the same statement for a specialist
    evidence: dict[str, Any] = field(default_factory=dict)
    source: str = ""               # page (and tab) where the numbers can be checked

    def to_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------ number grounding

_NUM = re.compile(r"(?<![A-Za-z0-9_.])[-−+]?\d[\d,]*(?:\.\d+)?(?:[eE][-−+]?\d+)?%?")


def _numbers(evidence: Any) -> list[float]:
    """All numeric values inside a (nested) evidence structure."""
    out: list[float] = []
    if isinstance(evidence, dict):
        for v in evidence.values():
            out += _numbers(v)
    elif isinstance(evidence, (list, tuple, set)):
        for v in evidence:
            out += _numbers(v)
    elif isinstance(evidence, (bool, np.bool_)):
        pass
    elif isinstance(evidence, (int, float, np.integer, np.floating)):
        if math.isfinite(float(evidence)):
            out.append(float(evidence))
    return out


def _matches(token: str, values: list[float]) -> bool:
    is_pct = token.endswith("%")
    raw = token.rstrip("%").replace(",", "").replace("−", "-").lstrip("+")
    x = abs(float(raw))
    mantissa = raw.lower().split("e")[0]
    decimals = len(mantissa.split(".")[1]) if "." in mantissa else 0
    if "e" in raw.lower():
        exp = int(raw.lower().split("e")[1].replace("−", "-"))
        tol = 0.5 * 10 ** (exp - decimals)
    else:
        tol = 0.5 * 10 ** (-decimals)
    for v in values:
        if decimals == 0 and not is_pct and "e" not in raw.lower():
            # A whole number must equal a whole-number value exactly (a count), so "1" never
            # passes just because some value like 1.25 rounds to it.
            if abs(abs(v) - round(abs(v))) < 1e-9 and round(abs(v)) == x:
                return True
            continue
        candidates = [abs(v) * 100] if is_pct else [abs(v), abs(v) * 100]
        if any(abs(c - x) <= tol * (1 + 1e-9) for c in candidates):
            return True
    return False


def ungrounded_numbers(text: str, evidence: Any) -> list[str]:
    """Numbers in ``text`` that cannot be traced to any number in ``evidence``.

    A decimal number counts as grounded if it equals an evidence value after the rounding shown
    in the text (2.47 matches 2.4689), or an evidence share written as a percentage (95% matches
    0.953). A whole number must equal a whole-number evidence value (a count) exactly. Digits
    inside words such as GSE19804, PC1, log2 or
    SPOCK2 are names, not figures, and are ignored.
    """
    values = _numbers(evidence)
    return [tok for tok in _NUM.findall(text) if not _matches(tok, values)]


# ------------------------------------------------------------------ formatting helpers

def _pct(share: float, decimals: int = 0) -> str:
    return f"{share * 100:.{decimals}f}%"


def _q(q: float) -> str:
    return f"{q:.1e}" if q < 0.001 else f"{q:.3f}"


def _strength(auc: float) -> str:
    if auc >= 0.9:
        return "very strong"
    if auc >= 0.8:
        return "strong"
    if auc >= 0.7:
        return "moderate"
    return "weak"


def _plural(n: int, word: str) -> str:
    return f"{n:,} {word}" + ("" if n == 1 else "s")


# ------------------------------------------------------------------ findings

def dataset_finding(acc: str, role: str, samples: pd.DataFrame, n_genes: int, n_pairs: int) -> Finding:
    n_t = int((samples["label"] == TUMOUR).sum())
    n_n = int(len(samples) - n_t)
    ev = {"tumour_samples": n_t, "normal_samples": n_n, "genes": int(n_genes), "complete_pairs": int(n_pairs)}
    pairs = f" {_plural(n_pairs, 'patient')} gave both a tumour and a normal sample." if n_pairs else ""
    return Finding(
        id=f"data_{acc}", kind=FINDING, title=f"What {acc} contains ({role})",
        text=f"{acc} has {_plural(n_t, 'tumour sample')} and {_plural(n_n, 'normal sample')}, "
             f"with {n_genes:,} genes measured after quality control.{pairs}",
        technical=f"{acc}: n_tumour={n_t}, n_normal={n_n}, genes after probe-to-gene collapse={n_genes:,}, "
                  f"complete tumour/normal pairs={n_pairs}.",
        evidence=ev, source="Data processing report")


def pca_finding(acc: str, pca_scores: pd.DataFrame, explained: pd.Series, n_genes: int) -> Finding:
    lab = (pca_scores["label"] == TUMOUR).astype(int)
    auc = float(roc_auc_score(lab, pca_scores["PC1"]))
    auc = max(auc, 1 - auc)                       # PC signs are arbitrary
    share = float(explained.iloc[0])
    ev = {"pc1_variance_share": share, "pc1_label_auc": auc, "genes_used": int(n_genes)}
    return Finding(
        id=f"pca_{acc}", kind=FINDING, title="Tumour and normal samples look different overall",
        text=f"Without being told which sample is which, the biggest pattern in {acc} (PC1) explains "
             f"{_pct(share)} of the variation in the {n_genes:,} most variable genes. That one pattern "
             f"separates tumour from normal samples with {_strength(auc)} accuracy (AUC {auc:.2f}).",
        technical=f"PCA on the top {n_genes:,} variance genes (selected without labels), centred. "
                  f"PC1 explains {_pct(share, 1)} of variance; post-hoc ROC AUC of PC1 score vs label = {auc:.3f}.",
        evidence=ev, source="Exploratory analysis → PCA")


def de_finding(acc: str, summary: dict) -> Finding:
    n_sig, up, down = summary["significant"], summary["higher_in_tumour"], summary["lower_in_tumour"]
    tested, alpha, fc = summary["genes_tested"], summary["alpha"], summary["min_abs_log2fc"]
    share = n_sig / tested if tested else 0.0
    ev = {"genes_tested": tested, "significant": n_sig, "higher_in_tumour": up, "lower_in_tumour": down,
          "significant_share": share, "alpha": alpha, "min_abs_log2fc": fc,
          "robust_significant": summary.get("robust_significant", 0)}
    if n_sig == 0:
        text = (f"Out of {tested:,} genes tested in {acc}, none passed both the false discovery rate "
                f"threshold (q < {alpha}) and the minimum change ({fc} log2 units).")
    else:
        lean = ("Equal numbers go up and down." if up == down else
                f"More genes go {'lower' if down > up else 'higher'} in tumour than the other way.")
        text = (f"Out of {tested:,} genes tested in {acc}, {n_sig:,} ({_pct(share, 1)}) differ clearly between "
                f"tumour and normal tissue: {up:,} are higher in tumour and {down:,} are lower. {lean}")
    return Finding(
        id=f"de_{acc}", kind=FINDING, title="How many genes change in tumour tissue", text=text,
        technical=f"{summary['test']} per gene, Benjamini–Hochberg FDR; significant = q < {alpha} and "
                  f"|log2FC| ≥ {fc}: {n_sig:,} genes ({up:,} up, {down:,} down). "
                  f"{summary.get('robust_significant', 0):,} also pass the {summary['robustness_test']} check.",
        evidence=ev, source="Statistical analysis → Volcano plot")


def top_genes_finding(acc: str, table: pd.DataFrame, n: int = 3) -> Finding | None:
    sig = table[table["significant"]]
    if sig.empty:
        return None
    up = sig[sig["log2_fold_change"] > 0].sort_values("q_value").head(n)
    down = sig[sig["log2_fold_change"] < 0].sort_values("q_value").head(n)
    ev: dict[str, Any] = {}
    parts_plain, parts_tech = [], []
    for name, frame in (("higher", up), ("lower", down)):
        if frame.empty:
            continue
        items = []
        for gene, row in frame.iterrows():
            ev[gene] = {"log2_fold_change": float(row["log2_fold_change"]), "q_value": float(row["q_value"]),
                        "fold": float(2 ** abs(row["log2_fold_change"]))}
            items.append((gene, row))
        parts_plain.append(f"Most clearly {name} in tumour: " + ", ".join(
            f"{g} (about {2 ** abs(r['log2_fold_change']):.1f}-fold)" for g, r in items) + ".")
        parts_tech.append(f"Top {name} by q: " + ", ".join(
            f"{g} log2FC {r['log2_fold_change']:+.2f}, q {_q(r['q_value'])}" for g, r in items) + ".")
    return Finding(
        id=f"topgenes_{acc}", kind=FINDING, title="The genes that change most reliably",
        text=" ".join(parts_plain), technical=" ".join(parts_tech), evidence=ev,
        source="Statistical analysis → Results table")


def replication_finding(primary: str, validation: str, rep: dict) -> Finding:
    m, same, repl = rep["measured_in_validation"], rep["same_direction"], rep["replicated"]
    r = rep["fold_change_correlation"]
    same_share = same / m if m else 0.0
    repl_share = repl / m if m else 0.0
    ev = {"significant_in_primary": rep["significant_in_primary"], "measured_in_validation": m,
          "same_direction": same, "same_direction_share": same_share, "replicated": repl,
          "replicated_share": repl_share, "fold_change_correlation": r}
    if m == 0:
        text = (f"None of the significant {primary} genes were measured in {validation}, so replication could not "
                "be checked.")
    else:
        text = (f"Of the {m:,} significant {primary} genes that {validation} also measures, {same:,} "
                f"({_pct(same_share)}) change in the same direction in the second, independent study, and "
                f"{repl:,} ({_pct(repl_share)}) are also significant there. Agreement between studies makes a "
                f"result more believable.")
    return Finding(
        id="replication", kind=FINDING, title="Do the results hold in a second study?", text=text,
        technical=f"{rep['significant_in_primary']:,} significant in {primary}; {m:,} on the {validation} chip. "
                  f"Same sign {same:,}/{m:,}; same sign and validation q below threshold {repl:,}/{m:,}; "
                  f"Pearson r of log2FC = {r:.2f}.",
        evidence=ev, source="Statistical analysis → Replication")


def candidates_finding(table: pd.DataFrame, n_show: int = 5) -> Finding:
    cand = table[table["is_candidate"]] if len(table) else table
    n = int(len(cand))
    names = list(cand.index[:n_show])
    ev = {"candidates": n, "checked": int(len(table)), "shown": names,
          **{g: {"auc_validation": float(cand.loc[g, "auc_validation"])} for g in names
             if pd.notna(cand.loc[g, "auc_validation"])}}
    if n == 0:
        text = "No gene passed all four candidate checks with the current settings."
    else:
        text = (f"{_plural(n, 'gene')} passed all four checks (significant, consistent across patients, "
                f"confirmed by a second test, and replicated in the second study). The strongest include "
                f"{', '.join(names)}. These are ideas for laboratory follow-up, not proven biomarkers.")
    return Finding(
        id="candidates", kind=HYPOTHESIS, title="Genes worth a closer look", text=text,
        technical=f"{n:,} of {len(table):,} significant genes meet all required criteria; ranked by validation "
                  f"single-gene AUC. Shown: {', '.join(names) or 'none'}.",
        evidence=ev, source="Gene expression explorer → Biomarker candidates")


def ml_findings(ml_summary: dict, cv_summary: pd.DataFrame, external: pd.DataFrame) -> list[Finding]:
    out = []
    models = [m for m in cv_summary.index if not m.startswith("Baseline")]
    best = max(models, key=lambda m: cv_summary.loc[m, "roc_auc_mean"])   # chosen by CV only
    cv_auc, cv_sd = float(cv_summary.loc[best, "roc_auc_mean"]), float(cv_summary.loc[best, "roc_auc_std"])
    base = float(cv_summary.loc["Baseline (majority class)", "roc_auc_mean"]) \
        if "Baseline (majority class)" in cv_summary.index else float("nan")
    meta = ml_summary.get("meta", {})
    ev = {"cv_auc_mean": cv_auc, "cv_auc_std": cv_sd, "baseline_auc": base,
          "n_patients": meta.get("n_patients"), "k_features": meta.get("k_features"),
          "cv_scheme_numbers": [float(t) for t in re.findall(r"\d+", str(meta.get("cv", "")))]}
    out.append(Finding(
        id="ml_cv", kind=FINDING, title="A model can learn the difference",
        text=f"Tested on patients it had not seen during training, the best model ({best.lower()}) tells tumour "
             f"from normal tissue with {_strength(cv_auc)} accuracy: AUC {cv_auc:.2f} (1.00 is perfect, "
             f"0.50 is guessing). A model that always guesses the same answer scores {base:.2f}.",
        technical=f"{meta.get('cv', 'grouped CV')}; {meta.get('k_features')} genes selected inside each fold. "
                  f"{best}: ROC AUC {cv_auc:.3f} ± {cv_sd:.3f}; majority baseline {base:.3f}. "
                  f"Best model chosen by CV score only, never by the external result.",
        evidence={**ev, "perfect": 1.0, "chance": 0.5}, source="Machine learning → Cross-validation"))
    if best in external.index:
        e = external.loc[best]
        ev2 = {"external_auc": float(e["roc_auc"]), "balanced_accuracy": float(e["balanced_accuracy"]),
               "sensitivity": float(e["sensitivity"]), "specificity": float(e["specificity"]),
               "n_test": meta.get("n_test"), "cv_auc_mean": cv_auc}
        drop = cv_auc - float(e["roc_auc"])
        ev2["auc_drop"] = drop
        trend = "held up well" if drop < 0.05 else ("dropped a little" if drop < 0.15 else "dropped clearly")
        out.append(Finding(
            id="ml_external", kind=FINDING, title="It still works on a different study",
            text=f"On {meta.get('n_test')} samples from a separate study and a different chip, used only once, the "
                 f"same model reached AUC {e['roc_auc']:.2f}. It found {_pct(e['sensitivity'])} of tumour samples "
                 f"and correctly cleared {_pct(e['specificity'])} of normal samples. Performance {trend} "
                 f"compared with cross-validation.",
            technical=f"External test (single use): ROC AUC {e['roc_auc']:.3f}, balanced accuracy "
                      f"{e['balanced_accuracy']:.3f}, sensitivity {e['sensitivity']:.3f}, specificity "
                      f"{e['specificity']:.3f}; CV − external AUC = {drop:.3f}.",
            evidence=ev2, source="Machine learning → External test"))
    sh = ml_summary.get("shuffled_check")
    if sh:
        ev3 = {k: float(v) for k, v in sh.items()}
        honest, leaky = sh["honest_auc_mean"], sh["leaky_auc_mean"]
        near_chance = abs(honest - 0.5) <= 0.15
        ev3.update({"chance": 0.5})
        if near_chance and leaky > honest:
            verdict = (f"the honest pipeline scored AUC {honest:.2f}, close to guessing, as it should. A deliberately "
                       f"leaky version scored {leaky:.2f} on the same meaningless labels. This supports that the "
                       f"reported scores are not produced by leakage.")
        else:
            verdict = (f"the honest pipeline scored AUC {honest:.2f} and a deliberately leaky version scored "
                       f"{leaky:.2f}. The honest score is further from guessing than expected, which can happen by "
                       f"chance with few samples, so treat the model scores with extra caution.")
        tech_note = (" Honest values slightly below chance are a known property of CV on pure noise."
                     if honest < 0.5 else "")
        out.append(Finding(
            id="ml_leakage", kind=CAVEAT, title="Checked for cheating (data leakage)",
            text="When the tumour/normal labels were shuffled at random, " + verdict,
            technical=f"Shuffled-label CV: honest AUC {honest:.3f} ± {sh['honest_auc_std']:.3f}; "
                      f"selection-before-CV (leaky) AUC {leaky:.3f} ± {sh['leaky_auc_std']:.3f}; chance = 0.5."
                      + tech_note,
            evidence=ev3, source="Machine learning → Leakage check"))
    return out


def standard_caveats(primary: str, validation: str, validation_pairs: int, validation_samples: int) -> list[Finding]:
    if validation_pairs * 2 >= validation_samples:
        pair_text = (f"In {validation}, {validation_pairs} patients appear to have both sample types, but this pairing "
                     f"is not confirmed by the study records, so the safer unpaired test was used there.")
    else:
        pair_text = (f"In {validation}, only {validation_pairs} patients appear to have both sample types out of "
                     f"{validation_samples} samples, and this pairing is not confirmed, so the safer unpaired test "
                     f"was used there.")
    out = [
        Finding(id="cav_population", kind=CAVEAT, title="Who was studied",
                text=f"{primary} comes from never-smoking women in Taiwan. Results may differ for smokers, men, "
                     f"or other populations, so they should not be generalised without more studies.",
                technical=f"{primary} cohort: non-smoking female patients (Taiwan). Population-specific effects "
                          "cannot be excluded.", evidence={}, source="About and limitations"),
        Finding(id="cav_pairing", kind=CAVEAT, title="The second study is treated as unpaired",
                text=pair_text,
                technical=f"{validation}: {validation_pairs} inferred complete pairs (unverified) among "
                          f"{validation_samples} samples; Welch t-test with Mann–Whitney check.",
                evidence={"complete_pairs": validation_pairs, "samples": validation_samples},
                source="Data processing report"),
        Finding(id="cav_association", kind=CAVEAT, title="Association is not cause",
                text="A gene that differs between tumour and normal tissue is associated with cancer here. That does "
                     "not show it causes cancer, and nothing in this app is a diagnostic test.",
                technical="Observational, bulk-tissue microarray data; differences may reflect cell-type mix, "
                          "inflammation or other confounders.", evidence={}, source="About and limitations"),
    ]
    if primary != "GSE19804":          # the population note is specific to that cohort
        out = [f for f in out if f.id != "cav_population"]
    return out


def gene_summary(gene: str, primary_acc: str, primary_row: pd.Series, consistency: float | None,
                 validation_acc: str | None = None, validation_row: pd.Series | None = None,
                 alpha: float = 0.05) -> Finding:
    """One-gene interpretation for the lookup box."""
    fc, q = float(primary_row["log2_fold_change"]), float(primary_row["q_value"])
    direction = "higher" if fc > 0 else "lower"
    sig = bool(primary_row.get("significant", False))
    ev: dict[str, Any] = {"log2_fold_change": fc, "fold": 2 ** abs(fc), "q_value": q, "alpha": alpha}
    text = (f"In {primary_acc}, {gene} is on average about {2 ** abs(fc):.1f}-fold {direction} in tumour tissue "
            f"(q = {_q(q)}). ")
    text += "This passes the significance rules." if sig else "This does not pass the significance rules."
    tech = f"{gene} ({primary_acc}): log2FC {fc:+.2f}, q {_q(q)}, significant={sig}"
    if consistency is not None and not math.isnan(consistency):
        ev["paired_consistency"] = consistency
        text += f" {_pct(consistency)} of patients show the change in the same direction."
        tech += f", paired direction agreement {_pct(consistency, 1)}"
    if validation_row is not None and validation_acc:
        vfc, vq = float(validation_row["log2_fold_change"]), float(validation_row["q_value"])
        ev.update({"validation_log2_fold_change": vfc, "validation_q_value": vq})
        same = np.sign(vfc) == np.sign(fc)
        agree = "agrees" if same and vq < alpha else ("points the same way but is not significant" if same
                                                      else "points the opposite way")
        text += f" In {validation_acc} the result {agree} (log2 change {vfc:+.2f}, q = {_q(vq)})."
        tech += f"; {validation_acc}: log2FC {vfc:+.2f}, q {_q(vq)}"
    elif validation_acc:
        text += f" {gene} is not measured in {validation_acc}, so it cannot be checked there."
    return Finding(id=f"gene_{gene}", kind=FINDING, title=f"What the data say about {gene}", text=text,
                   technical=tech + ".", evidence=ev, source="Gene expression explorer → Gene lookup")


# ------------------------------------------------------------------ report

def all_evidence(findings: list[Finding]) -> dict:
    return {f.id: f.evidence for f in findings}


def check_findings(findings: list[Finding]) -> dict[str, list[str]]:
    """Map finding id -> ungrounded numbers in its text or technical text (should be empty)."""
    bad = {}
    for f in findings:
        miss = ungrounded_numbers(f.text, f.evidence) + ungrounded_numbers(f.technical, f.evidence)
        if miss:
            bad[f.id] = miss
    return bad


def to_markdown(findings: list[Finding], title: str = "BioInsight AI interpretation report") -> str:
    lines = [f"# {title}", "",
             "Research and education only. Not a diagnostic tool. Every statement below is generated from "
             "the analysis results by fixed rules, and every number can be checked on the page named under it.", ""]
    headings = {FINDING: "Findings", HYPOTHESIS: "Hypotheses for follow-up", CAVEAT: "Caveats and limits"}
    for kind in KINDS:
        group = [f for f in findings if f.kind == kind]
        if not group:
            continue
        lines += [f"## {headings[kind]}", ""]
        for f in group:
            lines += [f"### {f.title}", "", f.text, "", f"*Technical:* {f.technical}", "",
                      f"*Check it:* {f.source}", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ assemble everything

def build_findings(primary_acc: str, p_genes: pd.DataFrame, p_samples: pd.DataFrame,
                   validation_acc: str, v_genes: pd.DataFrame, v_samples: pd.DataFrame, *,
                   alpha: float, min_fc: float,
                   ml: tuple[dict, pd.DataFrame, pd.DataFrame] | None = None) -> list[Finding]:
    """Run the same analyses the pages show and turn them into findings. Pure function, no I/O."""
    from bioinsight.analysis import eda
    from bioinsight.analysis import genes as ga
    from bioinsight.analysis.stats import complete_pairs, replication, run_de

    p_res = run_de(p_genes, p_samples, paired=True, alpha=alpha, min_abs_log2fc=min_fc)
    v_res = run_de(v_genes, v_samples, paired=False, alpha=alpha, min_abs_log2fc=min_fc)
    v_pairs = len(complete_pairs(v_samples))
    out = [dataset_finding(primary_acc, "primary", p_samples, p_genes.shape[0], len(complete_pairs(p_samples))),
           dataset_finding(validation_acc, "validation", v_samples, v_genes.shape[0], v_pairs)]
    pca = eda.run_pca(p_genes, p_samples, n_genes=min(1000, p_genes.shape[0]), n_components=5)
    out.append(pca_finding(primary_acc, pca.scores, pca.explained, pca.n_genes))
    out.append(de_finding(primary_acc, p_res.summary()))
    top = top_genes_finding(primary_acc, p_res.table)
    if top:
        out.append(top)
    rep = replication(p_res.table, v_res.table, alpha)
    out.append(replication_finding(primary_acc, validation_acc, rep))
    cand = ga.candidate_table(p_res.table, p_genes, p_samples, v_res.table, v_genes, v_samples,
                              ga.CandidateCriteria(alpha=alpha, min_abs_log2fc=min_fc))
    out.append(candidates_finding(cand))
    if ml is not None:
        out += ml_findings(*ml)
    out += standard_caveats(primary_acc, validation_acc, v_pairs, len(v_samples))
    return out
