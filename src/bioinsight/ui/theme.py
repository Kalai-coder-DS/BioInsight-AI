"""Scientific Emerald + Arctic Teal design system for the Streamlit app.

Colours live here once so every page and chart uses the same palette.
"""

from __future__ import annotations

from html import escape

import streamlit as st

PALETTE = {
    "deep_emerald": "#102D2B",
    "dark_teal": "#167D70",
    "mint": "#5BC6AC",
    "ice_green": "#E8F3EF",
    "amber": "#F2B84B",
    "coral": "#F17C70",
    "text_primary": "#18332F",
    "text_secondary": "#647A74",
    "background": "#F5F9F7",
}

# Group colours used consistently in every chart from Phase 4 onwards.
GROUP_COLOURS = {"Normal": PALETTE["dark_teal"], "Tumour": PALETTE["coral"]}

_CSS = """
<style>
.bi-hero {padding: 1.6rem 1.8rem; border-radius: 14px;
          background: linear-gradient(135deg, #102D2B 0%, #167D70 100%); color: #E8F3EF;
          margin-bottom: 1.2rem;}
.bi-hero h1 {color: #FFFFFF; font-size: 2.1rem; margin: 0 0 .3rem 0; padding: 0;}
.bi-hero p {color: #E8F3EF; margin: 0; font-size: 1.05rem;}
.bi-hero .bi-tag {display: inline-block; margin-top: .8rem; padding: .2rem .7rem;
                  border-radius: 999px; background: rgba(91,198,172,.25); font-size: .85rem;}
.bi-card {border: 1px solid rgba(22,125,112,.25); border-radius: 12px; padding: 1rem 1.1rem;
          background: rgba(232,243,239,.55); height: 100%;}
.bi-card .bi-label {font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; opacity: .75;}
.bi-card .bi-value {font-size: 1.6rem; font-weight: 700; margin: .15rem 0;}
.bi-card .bi-note {font-size: .85rem; opacity: .8;}
.bi-status-ok {color: #167D70; font-weight: 600;}
.bi-status-wait {color: #B7811F; font-weight: 600;}
</style>
"""


def apply_theme() -> None:
    """Inject the shared CSS once per page run."""
    st.markdown(_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str, tag: str | None = None) -> None:
    tag_html = f'<span class="bi-tag">{escape(tag)}</span>' if tag else ""
    st.markdown(
        f'<div class="bi-hero"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p>{tag_html}</div>',
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, note: str = "") -> None:
    """A small card with a label, a big value and an optional note. Values are escaped."""
    st.markdown(
        f'<div class="bi-card"><div class="bi-label">{escape(label)}</div>'
        f'<div class="bi-value">{escape(value)}</div><div class="bi-note">{escape(note)}</div></div>',
        unsafe_allow_html=True,
    )


def explain(what: str, why: str, how_to_read: str, meaning: str, technical: str | None = None) -> None:
    """The standard 'What am I looking at?' panel used on every page.

    Simple explanation first; the technical detail sits in a collapsed expander.
    """
    with st.container(border=True):
        st.markdown("**What am I looking at?**")
        st.markdown(f"- **What this does:** {what}\n- **Why it matters:** {why}\n"
                    f"- **How to read it:** {how_to_read}\n- **What it means:** {meaning}")
        if technical:
            with st.expander("Technical details"):
                st.markdown(technical)


def nav_link(page: str, label: str, icon: str | None = None) -> None:
    """st.page_link that degrades to plain text when the page is run on its own (tests, single-file runs)."""
    from streamlit.errors import StreamlitPageNotFoundError
    try:
        st.page_link(page, label=label, icon=icon)
    except StreamlitPageNotFoundError:
        st.markdown(f"**{label}**")
