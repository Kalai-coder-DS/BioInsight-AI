"""Glossary: plain-language definitions of every technical term used in the app."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from bioinsight.glossary import CATEGORIES, TERMS, search
from bioinsight.ui.theme import apply_theme, explain

apply_theme()

st.title("Glossary")
st.caption(f"{len(TERMS)} terms used in this app, explained simply first, with the technical meaning underneath.")

explain(
    what="Defines every scientific and technical word you meet in BioInsight AI.",
    why="You do not need a biology or statistics background to follow the results.",
    how_to_read="Type a word to search, or pick categories. Open a term to read its meaning; the technical line "
                "says exactly how this app uses it, and 'Seen on' tells you which page it appears on.",
    meaning="These are general definitions, not results from the study.",
)

c1, c2 = st.columns([2, 3])
query = c1.text_input("Search terms", placeholder="for example q-value, AUC, leakage")
cats = c2.pills("Categories", CATEGORIES, selection_mode="multi", default=list(CATEGORIES))
hits = search(query, cats or [])

if not hits:
    st.warning("No term matches. Try a shorter word or select more categories.")
else:
    st.caption(f"{len(hits)} of {len(TERMS)} terms")
    for cat in CATEGORIES:
        group = [t for t in hits if t.category == cat]
        if not group:
            continue
        st.subheader(cat)
        for t in group:
            with st.expander(t.term, expanded=bool(query)):
                st.markdown(t.plain)
                st.caption(f"Technical: {t.technical}")
                st.caption(f"Seen on: {t.page}")

st.download_button("Download glossary (CSV)",
                   pd.DataFrame([vars(t) for t in TERMS]).to_csv(index=False).encode("utf-8"),
                   file_name="bioinsight_glossary.csv", mime="text/csv", icon=":material/download:")
