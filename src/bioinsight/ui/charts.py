"""Plotly chart builders with one consistent, accessibility-checked style.

Group colours were checked with a colour-vision-deficiency validator against the app's
light (#F5F9F7) and dark (#0B1F1E) backgrounds: all checks pass in both themes. Shapes
(circle = Normal, diamond = Tumour) are a second cue so colour is never the only signal.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

GROUP_COLOURS = {
    "light": {"Normal": "#0A8F7E", "Tumour": "#D9534A"},
    "dark": {"Normal": "#2FB397", "Tumour": "#E8695C"},
}
GROUP_SYMBOLS = {"Normal": "circle", "Tumour": "diamond"}
GROUP_ORDER = ["Normal", "Tumour"]
# Single-hue teal ramp (light -> dark) for magnitudes such as correlation.
SEQUENTIAL = ["#E8F3EF", "#B9E0D4", "#7FC8B5", "#3FA893", "#167D70", "#0E5A51", "#102D2B"]


def theme_mode() -> str:
    """'dark' when the user picked the dark theme, otherwise 'light'."""
    try:
        return "dark" if getattr(st.context.theme, "type", "light") == "dark" else "light"
    except Exception:  # outside a running app (tests, scripts)
        return "light"


def colours() -> dict[str, str]:
    return GROUP_COLOURS[theme_mode()]


def _layout(fig: go.Figure, *, title: str | None = None, height: int = 420,
            xtitle: str | None = None, ytitle: str | None = None) -> go.Figure:
    fig.update_layout(
        title=title, height=height, margin=dict(l=10, r=10, t=50 if title else 20, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
        hoverlabel=dict(font_size=13), font=dict(size=13),
    )
    fig.update_xaxes(title=xtitle, showgrid=False, zeroline=False)
    fig.update_yaxes(title=ytitle, gridwidth=1, zeroline=False)
    return fig


def class_bar(counts: pd.DataFrame) -> go.Figure:
    c = colours()
    counts = counts.set_index("label").reindex([g for g in GROUP_ORDER if g in set(counts["label"])])
    fig = go.Figure(go.Bar(
        x=counts.index, y=counts["samples"], marker_color=[c[g] for g in counts.index],
        text=[f"{n} ({s:.0%})" for n, s in zip(counts["samples"], counts["share"], strict=True)],
        textposition="outside",
        hovertemplate="%{x}: %{y} samples<extra></extra>", width=0.5,
    ))
    fig.update_traces(marker_line_width=0, cliponaxis=False)
    return _layout(fig, height=320, ytitle="Samples")


def sample_boxes(summary: pd.DataFrame) -> go.Figure:
    """One box per sample from precomputed quartiles; whiskers at the 1st and 99th percentiles."""
    c = colours()
    order = summary.sort_values(["label", "median"]).index
    fig = go.Figure()
    for label in GROUP_ORDER:
        part = summary.loc[[i for i in order if summary.loc[i, "label"] == label]]
        if part.empty:
            continue
        fig.add_trace(go.Box(
            name=label, x=list(part.index), q1=part["q1"], median=part["median"], q3=part["q3"],
            lowerfence=part["p01"], upperfence=part["p99"], marker_color=c[label], line_width=1,
            fillcolor=c[label], opacity=0.85, boxpoints=False,
            hovertemplate="%{x}<br>median %{median:.2f}<br>Q1 %{q1:.2f} · Q3 %{q3:.2f}<extra>" + label + "</extra>",
        ))
    fig.update_xaxes(showticklabels=False)
    return _layout(fig, height=380, xtitle="Samples (sorted by group, then median)", ytitle="log2 expression")


def group_density(hist: pd.DataFrame) -> go.Figure:
    c = colours()
    fig = go.Figure()
    for label in GROUP_ORDER:
        part = hist[hist["label"] == label]
        if part.empty:
            continue
        fig.add_trace(go.Scatter(
            x=part["expression"], y=part["share"] * 100, mode="lines", name=label,
            line=dict(color=c[label], width=2),
            hovertemplate="log2 expression %{x:.1f}<br>%{y:.2f}% of values<extra>" + label + "</extra>",
        ))
    return _layout(fig, height=340, xtitle="log2 expression", ytitle="% of all values")


def pca_scatter(scores: pd.DataFrame, explained: pd.Series, x: str = "PC1", y: str = "PC2",
                connect_pairs: bool = False, highlight: list[str] | None = None) -> go.Figure:
    c = colours()
    fig = go.Figure()
    if connect_pairs:
        xs, ys = [], []
        for _, grp in scores.dropna(subset=["patient_id"]).groupby("patient_id"):
            if set(grp["label"]) == {"Normal", "Tumour"} and len(grp) == 2:
                n, t = grp[grp["label"] == "Normal"].iloc[0], grp[grp["label"] == "Tumour"].iloc[0]
                xs += [n[x], t[x], None]
                ys += [n[y], t[y], None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="Same patient",
                                 line=dict(color="rgba(100,122,116,0.35)", width=1), hoverinfo="skip"))
    for label in GROUP_ORDER:
        part = scores[scores["label"] == label]
        if part.empty:
            continue
        fig.add_trace(go.Scatter(
            x=part[x], y=part[y], mode="markers", name=label,
            marker=dict(color=c[label], symbol=GROUP_SYMBOLS[label], size=10,
                        line=dict(width=1.5, color="rgba(255,255,255,0.9)")),
            customdata=np.stack([part.index, part["patient_id"].fillna("?")], axis=1),
            hovertemplate=("%{customdata[0]}<br>patient %{customdata[1]}<br>"
                           f"{x} %{{x:.1f}} · {y} %{{y:.1f}}<extra>{label}</extra>"),
        ))
    if highlight:
        part = scores.loc[[h for h in highlight if h in scores.index]]
        fig.add_trace(go.Scatter(x=part[x], y=part[y], mode="markers+text", name="Flagged",
                                 marker=dict(size=18, color="rgba(0,0,0,0)", line=dict(width=2, color="#F2B84B")),
                                 text=list(part.index), textposition="top center", hoverinfo="skip"))
    return _layout(fig, height=480, xtitle=f"{x} ({explained[x]:.0%} of variance)",
                   ytitle=f"{y} ({explained[y]:.0%} of variance)")


def scree(explained: pd.Series) -> go.Figure:
    fig = go.Figure(go.Bar(x=explained.index, y=explained.values * 100, marker_color=SEQUENTIAL[4],
                           hovertemplate="%{x}: %{y:.1f}% of variance<extra></extra>", width=0.55))
    return _layout(fig, height=260, ytitle="% of variance")


def correlation_heatmap(corr: pd.DataFrame, samples: pd.DataFrame) -> go.Figure:
    """Clustered sample-correlation heatmap with a group strip on top (same x-axis)."""
    c = colours()
    labels = samples.reindex(corr.index)["label"].fillna("?")
    order = [g for g in GROUP_ORDER if g in set(labels)]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.04, 0.96], vertical_spacing=0.01)
    strip_scale = [[0, c[order[0]]], [1, c[order[-1]]]]
    fig.add_trace(go.Heatmap(
        z=[[order.index(lab) if lab in order else 0 for lab in labels]], x=list(corr.columns),
        colorscale=strip_scale, showscale=False, zmin=0, zmax=max(len(order) - 1, 1),
        text=[list(labels.values)], hovertemplate="%{x}: %{text}<extra></extra>"), row=1, col=1)
    hover = [[f"{a} ({labels[a]}) vs {b} ({labels[b]})" for b in corr.columns] for a in corr.index]
    z = corr.to_numpy(copy=True)
    np.fill_diagonal(z, np.nan)  # a sample vs itself (r = 1) would swamp the colour scale
    fig.add_trace(go.Heatmap(
        z=z, x=list(corr.columns), y=list(corr.index), colorscale=SEQUENTIAL,
        zmin=float(np.nanmin(z)), zmax=float(np.nanmax(z)), text=hover, hoverongaps=False,
        hovertemplate="%{text}<br>r = %{z:.3f}<extra></extra>",
        colorbar=dict(title="r", thickness=12, len=0.9, y=0.45)), row=2, col=1)
    fig.update_xaxes(showticklabels=False, ticks="")
    fig.update_yaxes(showticklabels=False, ticks="", showgrid=False)
    fig.update_yaxes(autorange="reversed", row=2, col=1)
    _layout(fig, height=600)
    fig.update_xaxes(title="Samples (clustered by similarity); top strip = group", row=2, col=1)
    return fig


# ---------------------------------------------------------------- Phase 5: statistics

CALL_ORDER = ["Higher in tumour", "Lower in tumour", "Not significant"]
NS_GREY = "rgba(100,122,116,0.35)"


def call_colours() -> dict[str, str]:
    c = colours()
    return {"Higher in tumour": c["Tumour"], "Lower in tumour": c["Normal"], "Not significant": NS_GREY}


def volcano(table: pd.DataFrame, alpha: float, min_fc: float, label_top: int = 10) -> go.Figure:
    """log2 fold change (x) against -log10 p (y); colour = significance call (q-value and effect)."""
    cc = call_colours()
    fig = go.Figure()
    for call in reversed(CALL_ORDER):          # grey first, so coloured points sit on top
        part = table[table["call"] == call]
        if part.empty:
            continue
        fig.add_trace(go.Scattergl(
            x=part["log2_fold_change"], y=part["neg_log10_p"], mode="markers",
            name=f"{call} ({len(part):,})",
            marker=dict(color=cc[call], size=5 if call == "Not significant" else 6,
                        symbol="diamond" if call == "Higher in tumour" else "circle"),
            customdata=np.stack([part.index, part["q_value"], part["fold_change"]], axis=1),
            hovertemplate=("<b>%{customdata[0]}</b><br>log2 fold change %{x:.2f} "
                           "(×%{customdata[2]:.2f})<br>p %{y:.1f} on −log10 scale<br>"
                           "q = %{customdata[1]:.2e}<extra>" + call + "</extra>"),
        ))
    for x in (-min_fc, min_fc):
        fig.add_vline(x=x, line_dash="dot", line_color="rgba(100,122,116,0.7)", line_width=1)
    sig = table[table["significant"]]
    if len(sig):
        p_cut = sig["p_value"].max()
        fig.add_hline(y=-np.log10(p_cut), line_dash="dot", line_color="rgba(100,122,116,0.7)", line_width=1,
                      annotation_text=f"q = {alpha}", annotation_position="top left")
        top = sig.reindex(sig["neg_log10_p"].sort_values(ascending=False).index).head(label_top)
        for gene, row in top.iterrows():
            fig.add_annotation(x=row["log2_fold_change"], y=row["neg_log10_p"], text=str(gene),
                               showarrow=False, yshift=10, font=dict(size=11))
    lim = float(np.nanmax(np.abs(table["log2_fold_change"]))) * 1.08 if len(table) else 1.0
    fig.update_xaxes(range=[-max(lim, min_fc * 1.2), max(lim, min_fc * 1.2)])  # symmetric: up and down look equal
    return _layout(fig, height=540, xtitle="log2 fold change (tumour vs normal)",
                   ytitle="−log10 p-value (higher = stronger evidence)")


def p_histogram(table: pd.DataFrame) -> go.Figure:
    p = table["p_value"].dropna()
    fig = go.Figure(go.Histogram(x=p, xbins=dict(start=0, end=1, size=0.02), marker_color=SEQUENTIAL[4],
                                 marker_line_width=1, marker_line_color="rgba(245,249,247,1)",
                                 hovertemplate="p from %{x}<br>%{y} genes<extra></extra>"))
    expected = len(p) * 0.02
    fig.add_hline(y=expected, line_dash="dot", line_color="rgba(100,122,116,0.8)",
                  annotation_text="expected if no gene differed", annotation_position="top right")
    return _layout(fig, height=320, xtitle="p-value", ytitle="Genes")


def replication_scatter(detail: pd.DataFrame, primary: str, validation: str) -> go.Figure:
    c = colours()
    fig = go.Figure()
    for flag, name, colour in ((True, "Replicated", c["Tumour"]), (False, "Not replicated", NS_GREY)):
        part = detail[detail["replicated"] == flag]
        if part.empty:
            continue
        fig.add_trace(go.Scattergl(
            x=part["log2fc_primary"], y=part["log2fc_validation"], mode="markers", name=f"{name} ({len(part):,})",
            marker=dict(color=colour, size=6, symbol="diamond" if flag else "circle"),
            text=list(part.index),
            hovertemplate="<b>%{text}</b><br>" + primary + " %{x:.2f}<br>" + validation +
                          " %{y:.2f}<extra></extra>"))
    fig.add_hline(y=0, line_color="rgba(100,122,116,0.5)", line_width=1)
    fig.add_vline(x=0, line_color="rgba(100,122,116,0.5)", line_width=1)
    return _layout(fig, height=460, xtitle=f"log2 fold change in {primary}",
                   ytitle=f"log2 fold change in {validation}")


# ---------------------------------------------------------------- Phase 6: gene intelligence

# Blue (low) - grey - amber (high): deliberately different from the teal/red group colours,
# so "high expression" is never confused with "tumour".
DIVERGING = [[0.0, "#2C6E91"], [0.5, "#EEF2F0"], [1.0, "#C98A12"]]


def gene_plot(profile: pd.DataFrame, gene: str, connect_pairs: bool) -> go.Figure:
    """Expression of one gene per sample: Normal left, Tumour right, optional line per patient."""
    c = colours()
    fig = go.Figure()
    xpos = {"Normal": 0, "Tumour": 1}
    rng = np.random.default_rng(0)  # fixed jitter so the picture is identical on every run
    jitter = pd.Series(rng.uniform(-0.12, 0.12, len(profile)), index=profile.index)
    if connect_pairs:
        xs, ys = [], []
        for _, grp in profile.dropna(subset=["patient_id"]).groupby("patient_id"):
            if len(grp) == 2 and set(grp["label"]) == {"Normal", "Tumour"}:
                g = grp.sort_values("label")
                xs += [xpos[lab] + jitter[i] for i, lab in zip(g.index, g["label"], strict=True)] + [None]
                ys += list(g["expression"]) + [None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="Same patient",
                                 line=dict(color="rgba(100,122,116,0.3)", width=1), hoverinfo="skip"))
    for label in GROUP_ORDER:
        part = profile[profile["label"] == label]
        if part.empty:
            continue
        fig.add_trace(go.Box(y=part["expression"], x=[xpos[label]] * len(part), name=f"{label} spread",
                             marker_color=c[label], boxpoints=False, width=0.45, fillcolor="rgba(0,0,0,0)",
                             line_width=1.5, showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=[xpos[label] + jitter[i] for i in part.index], y=part["expression"], mode="markers", name=label,
            marker=dict(color=c[label], symbol=GROUP_SYMBOLS[label], size=8,
                        line=dict(width=1, color="rgba(255,255,255,0.9)")),
            customdata=np.stack([part.index, part["patient_id"].fillna("?")], axis=1),
            hovertemplate="%{customdata[0]} · patient %{customdata[1]}<br>log2 expression %{y:.2f}<extra>"
                          + label + "</extra>"))
    fig.update_xaxes(tickvals=[0, 1], ticktext=["Normal", "Tumour"], range=[-0.6, 1.6])
    return _layout(fig, height=420, ytitle=f"{gene} log2 expression")


def expression_heatmap(data, samples: pd.DataFrame) -> go.Figure:
    """Row-z-scored heatmap (genes x samples) with a group strip on top."""
    c = colours()
    z = data.z
    labels = samples.reindex(z.columns)["label"].fillna("?")
    order = [g for g in GROUP_ORDER if g in set(labels)]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.04, 0.96], vertical_spacing=0.01)
    fig.add_trace(go.Heatmap(
        z=[[order.index(lab) if lab in order else 0 for lab in labels]], x=list(z.columns),
        colorscale=[[0, c[order[0]]], [1, c[order[-1]]]], showscale=False, zmin=0, zmax=max(len(order) - 1, 1),
        text=[list(labels.values)], hovertemplate="%{x}: %{text}<extra></extra>"), row=1, col=1)
    lim = float(np.nanpercentile(np.abs(z.to_numpy()), 98)) or 1.0
    fig.add_trace(go.Heatmap(
        z=z.to_numpy(), x=list(z.columns), y=list(z.index), colorscale=DIVERGING, zmin=-lim, zmax=lim, zmid=0,
        hovertemplate="%{y} in %{x}<br>z = %{z:.2f}<extra></extra>",
        colorbar=dict(title="z", thickness=12, len=0.9, y=0.45)), row=2, col=1)
    fig.update_xaxes(showticklabels=False, ticks="")
    fig.update_yaxes(showticklabels=False, ticks="", showgrid=False, row=1, col=1)
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(size=10),
                     showticklabels=len(z) <= 60, row=2, col=1)
    _layout(fig, height=max(420, min(1100, 16 * len(z) + 120)))
    fig.update_xaxes(title="Samples (clustered); top strip = group", row=2, col=1)
    return fig


# ---------------------------------------------------------------- Phase 7: machine learning

MODEL_COLOURS = {"Baseline (majority class)": "#8A9A95", "Logistic regression": "#167D70",
                 "Linear SVM": "#C98A12", "Random forest": "#2C6E91"}


def metric_dots(folds: pd.DataFrame, metric: str, label: str) -> go.Figure:
    """Every CV fold as a dot per model, with the mean as a bar-free marker: shows spread, not just averages."""
    fig = go.Figure()
    order = [m for m in MODEL_COLOURS if m in set(folds["model"])]
    for i, name in enumerate(order):
        part = folds[folds["model"] == name]
        jitter = np.linspace(-0.15, 0.15, len(part)) if len(part) > 1 else [0]
        fig.add_trace(go.Scatter(x=part[metric], y=[i + j for j in jitter], mode="markers", name=name,
                                 marker=dict(color=MODEL_COLOURS[name], size=8, opacity=0.6), showlegend=False,
                                 hovertemplate=f"{name}<br>{label} %{{x:.3f}}<extra>one fold</extra>"))
        fig.add_trace(go.Scatter(x=[part[metric].mean()], y=[i], mode="markers", showlegend=False,
                                 marker=dict(color=MODEL_COLOURS[name], size=16, symbol="line-ns-open",
                                             line=dict(width=3)),
                                 hovertemplate=f"{name}<br>mean {label} %{{x:.3f}}<extra></extra>"))
    fig.update_yaxes(tickvals=list(range(len(order))), ticktext=order, autorange="reversed")
    fig.add_vline(x=0.5, line_dash="dot", line_color="rgba(100,122,116,0.7)",
                  annotation_text="chance", annotation_position="top")
    fig.update_xaxes(range=[min(0.3, folds[metric].min() - 0.05), 1.02])
    return _layout(fig, height=300, xtitle=f"{label} per cross-validation fold (vertical mark = mean)")


def roc_plot(points: pd.DataFrame, auc: pd.Series) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Chance",
                             line=dict(color="rgba(100,122,116,0.6)", dash="dot", width=1), hoverinfo="skip"))
    for name, colour in MODEL_COLOURS.items():
        part = points[points["model"] == name]
        if part.empty or name.startswith("Baseline"):
            continue
        fig.add_trace(go.Scatter(x=part["fpr"], y=part["tpr"], mode="lines", name=f"{name} (AUC {auc[name]:.3f})",
                                 line=dict(color=colour, width=2, shape="hv"),
                                 hovertemplate="false positive rate %{x:.2f}<br>true positive rate %{y:.2f}"
                                               f"<extra>{name}</extra>"))
    fig.update_xaxes(range=[-0.01, 1.01], constrain="domain")
    fig.update_yaxes(range=[-0.01, 1.01], constrain="domain")
    return _layout(fig, height=480, xtitle="False positive rate (normal called tumour)",
                   ytitle="True positive rate (tumour found)")


def confusion_plot(matrix: list[list[int]]) -> go.Figure:
    z = np.array(matrix)
    text = [[f"{z[0][0]}<br>normal correctly called normal", f"{z[0][1]}<br>normal called tumour"],
            [f"{z[1][0]}<br>tumour missed", f"{z[1][1]}<br>tumour correctly found"]]
    fig = go.Figure(go.Heatmap(z=z, x=["Predicted normal", "Predicted tumour"],
                               y=["Actually normal", "Actually tumour"],
                               colorscale=SEQUENTIAL[:5], showscale=False, text=text, texttemplate="%{text}",
                               textfont=dict(size=13), hoverinfo="skip"))
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, height=300)


def importance_bar(imp: pd.DataFrame, title: str) -> go.Figure:
    c = colours()
    imp = imp.iloc[::-1]
    if "weight" in imp:
        col = [c["Tumour"] if w > 0 else c["Normal"] for w in imp["weight"]]
        x = imp["weight"]
        xt = "Model weight (positive pushes towards tumour)"
    else:
        col = SEQUENTIAL[4]
        x = imp["importance"]
        xt = "Importance (share of the forest's splitting gain)"
    fig = go.Figure(go.Bar(x=x, y=list(imp.index), orientation="h", marker_color=col,
                           hovertemplate="%{y}: %{x:.3f}<extra></extra>"))
    return _layout(fig, height=max(320, 22 * len(imp) + 80), xtitle=xt, title=title)
