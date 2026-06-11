"""ClearGap AI — Streamlit application entry point.

Run:  streamlit run app.py

Pages are added incrementally as features are built (see REQUIREMENTS.md
build sequence and docs/).
"""

import streamlit as st

from ai.rag import KnowledgeBase, build_corpus
from engine.measure_engine import evaluate_population
from ingestion.loader import load_datastore
from ui import pages

st.set_page_config(page_title="ClearGap AI", page_icon="🩺", layout="wide")


@st.cache_resource
def get_store():
    """Load and validate the synthetic dataset once per session."""
    return load_datastore()


def get_results(store):
    """Deterministic engine results. Cheap to recompute (≈150 members)."""
    return evaluate_population(store)


@st.cache_resource
def get_knowledge_base(_store, signature: int):
    """Build the RAG knowledge base once; rebuild if the data changes
    (signature = encounter count, which grows after the AI workflow)."""
    results = evaluate_population(_store)
    return KnowledgeBase(build_corpus(_store, results))


def main():
    st.sidebar.title("🩺 ClearGap AI")
    st.sidebar.caption("AI-assisted Healthcare Quality Review")
    st.sidebar.markdown("**Rules decide. AI assists.**")

    store = get_store()
    results = get_results(store)

    page = st.sidebar.radio("Navigate", [
        "Population Dashboard",
        "Prioritized Worklist",
        "Member Drill-Down",
        "Clinical Evidence Review",
        "Ask ClearGap",
    ])

    st.sidebar.divider()
    st.sidebar.caption(f"{len(store.members)} members loaded")

    if page == "Population Dashboard":
        pages.render_dashboard(store, results)
    elif page == "Prioritized Worklist":
        pages.render_worklist(store, results)
    elif page == "Member Drill-Down":
        pages.render_member(store, results)
    elif page == "Clinical Evidence Review":
        pages.render_evidence_review(store)
    elif page == "Ask ClearGap":
        kb = get_knowledge_base(store, len(store.encounters))
        pages.render_ask(kb, store, results)


if __name__ == "__main__":
    main()
