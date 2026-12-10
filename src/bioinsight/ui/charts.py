"""Plotly chart builders with one consistent, accessibility-checked style.

Group colours were checked with a colour-vision-deficiency validator against the app's
light (#F5F9F7) and dark (#0B1F1E) backgrounds: all checks pass in both themes. Shapes
(circle = Normal, diamond = Tumour) are a second cue so colour is never the only signal.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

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
        text=[f"{n} ({s:.0%})" for n, s in zip(counts["samples"], counts["share"])], textposition="outside",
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
        z=[[order.index(l) if l in order else 0 for l in labels]], x=list(corr.columns),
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
