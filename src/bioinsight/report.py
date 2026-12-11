"""Build a self-contained, printable report (HTML and Markdown) from the saved results.

No numbers are created here: text comes from the interpretation findings (already number-checked)
and tables are copied from the analysis results. All text is HTML-escaped.
"""

from __future__ import annotations

import platform
from datetime import datetime, timezone
from html import escape

import pandas as pd

from bioinsight.analysis import interpret as it

SECTIONS = {
    "summary": "Key messages",
    "datasets": "Datasets",
    "methods": "Methods",
    "findings": "Findings, hypotheses and caveats",
    "genes": "Top changed genes",
    "candidates": "Biomarker candidates",
    "models": "Model performance",
    "reproducibility": "Reproducibility",
}

METHODS = [
    ("Data", "Processed GEO series matrices; probes mapped to one gene symbol; several probes per gene collapsed "
             "by highest mean; log2 applied only where the GEO2R rule required it."),
    ("Exploration", "PCA on the most variable genes, chosen without using labels; sample correlation; robust "
                    "outlier flags (flagged, never removed automatically)."),
    ("Differential expression", "Primary study: paired t-test with Wilcoxon signed-rank check. Validation study: "
                                "Welch t-test with Mann–Whitney check. Benjamini–Hochberg false discovery rate."),
    ("Candidates", "Significant, consistent in most patients, confirmed by the rank-based test, and replicated in "
                   "the validation study."),
    ("Machine learning", "Within-sample rank then per-study gene standardisation; gene selection and scaling inside "
                         "the pipeline; repeated cross-validation grouped by patient; one external test on the "
                         "validation study; shuffled-label leakage check."),
    ("Interpretation", "Rule-based sentences; every number checked against the results."),
]

KEY_IDS = ("pca_", "de_", "replication", "ml_cv", "ml_external")

_CSS = """
body{font-family:'Segoe UI',system-ui,sans-serif;color:#18332F;background:#FFFFFF;max-width:960px;margin:2rem auto;
padding:0 1.2rem;line-height:1.55}
header{background:linear-gradient(135deg,#102D2B,#167D70);color:#E8F3EF;padding:1.6rem 1.8rem;border-radius:14px}
header h1{margin:0 0 .3rem 0;color:#fff} header p{margin:.2rem 0}
h2{color:#102D2B;border-bottom:2px solid #5BC6AC;padding-bottom:.2rem;margin-top:2rem}
h3{color:#167D70;margin-bottom:.2rem}
.note{background:#FFF6E3;border-left:4px solid #F2B84B;padding:.6rem .9rem;border-radius:6px}
.card{border:1px solid #CFE6DF;border-radius:10px;padding:.7rem 1rem;margin:.6rem 0;background:#F5F9F7}
.kind{display:inline-block;font-size:.75rem;padding:.1rem .5rem;border-radius:999px;margin-right:.4rem;
background:#E8F3EF;color:#0E5A51;text-transform:uppercase;letter-spacing:.04em}
.tech,.src{font-size:.85rem;color:#647A74;margin:.3rem 0 0 0}
table{border-collapse:collapse;width:100%;font-size:.85rem;margin:.6rem 0}
th{background:#E8F3EF;text-align:left} th,td{border:1px solid #CFE6DF;padding:.3rem .5rem}
td.num{text-align:right;font-variant-numeric:tabular-nums}
@media print{header{-webkit-print-color-adjust:exact;print-color-adjust:exact} .card{break-inside:avoid}}
"""


def _fmt(v) -> str:
    if isinstance(v, (bool,)) or v is None:
        return "" if v is None else ("Yes" if v else "No")
    if isinstance(v, (int,)) and not isinstance(v, bool):
        return f"{v:,}"
    if isinstance(v, float):
        if pd.isna(v):
            return "–"
        return f"{v:.1e}" if 0 < abs(v) < 0.001 else f"{v:.3f}"
    return str(v)


def _html_table(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "<p>No rows.</p>"
    head = "".join(f"<th>{escape(str(c))}</th>" for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = "".join(
            f'<td class="num">{escape(_fmt(v))}</td>' if isinstance(v, (int, float)) and not isinstance(v, bool)
            else f"<td>{escape(_fmt(v))}</td>" for v in r)
        rows.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def _md_table(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "No rows.\n"
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(_fmt(v).replace("|", "/") for v in r) + " |")
    return "\n".join(lines) + "\n"


def top_genes_table(de: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    sig = de[de["significant"]]
    parts = [sig[sig["log2_fold_change"] > 0].sort_values("q_value").head(n),
             sig[sig["log2_fold_change"] < 0].sort_values("q_value").head(n)]
    out = pd.concat(parts)
    return pd.DataFrame({"Gene": out.index, "Direction in tumour": out["call"].values,
                         "log2 fold change": out["log2_fold_change"].astype(float).values,
                         "q-value": out["q_value"].astype(float).values})


def candidates_table(cand: pd.DataFrame, n: int = 20) -> pd.DataFrame:
    c = cand[cand["is_candidate"]].head(n) if len(cand) else cand
    if c.empty:
        return pd.DataFrame()
    return pd.DataFrame({"Gene": c.index, "log2 fold change": c["log2_fold_change"].astype(float).values,
                         "q-value": c["q_value"].astype(float).values,
                         "Patients agreeing": c["paired_consistency"].astype(float).values,
                         "AUC (primary)": c["auc_primary"].astype(float).values,
                         "AUC (validation)": c["auc_validation"].astype(float).values})


def models_tables(cv: pd.DataFrame | None, ext: pd.DataFrame | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    if cv is None or ext is None:
        return pd.DataFrame(), pd.DataFrame()
    cvt = pd.DataFrame({"Model": cv.index, "AUC mean": cv["roc_auc_mean"].astype(float).values,
                        "AUC SD": cv["roc_auc_std"].astype(float).values,
                        "Balanced accuracy": cv["balanced_accuracy_mean"].astype(float).values})
    ext = ext.reindex(cv.index)
    ext_t = pd.DataFrame({"Model": ext.index, "AUC": ext["roc_auc"].astype(float).values,
                          "Balanced accuracy": ext["balanced_accuracy"].astype(float).values,
                          "Sensitivity": ext["sensitivity"].astype(float).values,
                          "Specificity": ext["specificity"].astype(float).values})
    return cvt, ext_t


def build_report(results, *, project: str, version: str, sections: list[str] | None = None,
                 generated_at: datetime | None = None) -> tuple[str, str]:
    """Return (html, markdown) for the chosen sections, in the fixed SECTIONS order."""
    chosen = [s for s in SECTIONS if sections is None or s in sections]
    when = (generated_at or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")
    findings = results.findings
    disclaimer = ("Research and education only. This report describes associations in public research data. "
                  "It is not a diagnostic test and must not be used for decisions about anyone's health.")
    h = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{escape(project)} report</title>"
         f"<style>{_CSS}</style></head><body>",
         f"<header><h1>{escape(project)} report</h1><p>Lung tumour vs normal tissue gene expression</p>"
         f"<p>Generated {escape(when)} · version {escape(version)}</p></header>",
         f"<p class='note'>{escape(disclaimer)}</p>"]
    m = [f"# {project} report", "", f"Generated {when} · version {version}", "", f"> {disclaimer}", ""]

    def add(title: str, html_body: str, md_body: str) -> None:
        h.append(f"<h2>{escape(title)}</h2>{html_body}")
        m.extend([f"## {title}", "", md_body, ""])

    for sec in chosen:
        title = SECTIONS[sec]
        if sec == "summary":
            keys = [f for f in findings if f.id.startswith(KEY_IDS)]
            add(title, "<ul>" + "".join(f"<li>{escape(f.text)}</li>" for f in keys) + "</ul>",
                "\n".join(f"- {f.text}" for f in keys))
        elif sec == "datasets":
            add(title, _html_table(results.datasets), _md_table(results.datasets))
        elif sec == "methods":
            add(title, "".join(f"<p><b>{escape(a)}.</b> {escape(b)}</p>" for a, b in METHODS),
                "\n".join(f"- **{a}.** {b}" for a, b in METHODS))
        elif sec == "findings":
            hb, mb = [], []
            for kind, label in ((it.FINDING, "Finding"), (it.HYPOTHESIS, "Hypothesis"), (it.CAVEAT, "Caveat")):
                for f in (x for x in findings if x.kind == kind):
                    hb.append(f"<div class='card'><span class='kind'>{label}</span><b>{escape(f.title)}</b>"
                              f"<p>{escape(f.text)}</p><p class='tech'>Technical: {escape(f.technical)}</p>"
                              f"<p class='src'>Check it: {escape(f.source)}</p></div>")
                    mb.append(f"### {label}: {f.title}\n\n{f.text}\n\n*Technical:* {f.technical}\n\n"
                              f"*Check it:* {f.source}\n")
            add(title, "".join(hb), "\n".join(mb))
        elif sec == "genes":
            t = top_genes_table(results.primary_de)
            add(title, "<p>Most reliable changes in the primary study (lowest q-value), up to 15 each way.</p>"
                + _html_table(t), _md_table(t))
        elif sec == "candidates":
            t = candidates_table(results.candidates)
            note = "Ideas for laboratory follow-up, not proven biomarkers. Up to 20 shown."
            add(title, f"<p>{escape(note)}</p>" + _html_table(t), note + "\n\n" + _md_table(t))
        elif sec == "models":
            cvt, ext_t = models_tables(results.ml_cv, results.ml_external)
            if cvt.empty:
                add(title, "<p>Models have not been trained yet.</p>", "Models have not been trained yet.")
            else:
                add(title, "<h3>Cross-validation (patients unseen in training)</h3>" + _html_table(cvt)
                    + "<h3>External test (separate study, used once)</h3>" + _html_table(ext_t),
                    "**Cross-validation**\n\n" + _md_table(cvt) + "\n**External test**\n\n" + _md_table(ext_t))
        elif sec == "reproducibility":
            rows = pd.DataFrame({"Item": ["App version", "Python", "FDR threshold", "Minimum |log2FC|", "Generated"],
                                 "Value": [version, platform.python_version(),
                                           str(results.settings_used.get("fdr_alpha")),
                                           str(results.settings_used.get("min_abs_log2_fold_change")), when]})
            add(title, _html_table(rows), _md_table(rows))
    h.append("</body></html>")
    return "".join(h), "\n".join(m)
