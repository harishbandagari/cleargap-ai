"""ClearGap AI — Streamlit page renderers.

Each feature adds one render_* function here; app.py wires them into the nav.
Kept dependency-light (Streamlit's native charts only).
"""

import pandas as pd
import streamlit as st

from ai.pipeline import run_evidence_workflow
from engine import analytics
from engine.measure_engine import evaluate_population
from engine.models import ComplianceStatus, MeasureCode

STATUS_COLORS = {
    "Compliant": "#1a7f37",
    "Non-Compliant": "#cf222e",
    "Excluded": "#9a6700",
    "Not Eligible": "#57606a",
}


# ── Feature 1: Population Dashboard ─────────────────────────────────────


def render_dashboard(store, results):
    st.header("Population Quality Dashboard")
    st.caption("Population-level HEDIS compliance — all figures from the deterministic engine.")

    summary = analytics.population_summary(results)

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Members", summary["total_members"])
    c2.metric("Open Care Gaps", summary["total_open_gaps"])
    c3.metric("Members With Gaps", summary["members_with_gaps"])

    st.subheader("Compliance Rate by Measure")
    df = pd.DataFrame(summary["per_measure"])
    rate_df = df.set_index("measure")["compliance_rate"]
    st.bar_chart(rate_df, color="#2563eb", height=260)

    st.subheader("Measure Detail")
    display = df[["measure", "name", "denominator", "compliant",
                  "open_gaps", "excluded", "compliance_rate"]].rename(columns={
        "measure": "Code", "name": "Measure", "denominator": "Denominator",
        "compliant": "Compliant", "open_gaps": "Open Gaps",
        "excluded": "Excluded", "compliance_rate": "Rate %",
    })
    st.dataframe(display, hide_index=True, use_container_width=True)

    st.subheader("Open Gap Distribution")
    gap_df = pd.Series(summary["gap_distribution"], name="Open Gaps")
    st.bar_chart(gap_df, color="#cf222e", height=240)


# ── Feature 2: Prioritized Worklist ─────────────────────────────────────


def render_worklist(store, results):
    st.header("Prioritized Care-Manager Worklist")
    st.caption("Members with open gaps, ranked by a deterministic priority score "
               "(open-gap count, synthetic risk, age).")

    worklist = analytics.build_worklist(store, results)
    if not worklist:
        st.success("No open care gaps in the population.")
        return

    priorities = ["All"] + ["High", "Medium", "Low"]
    choice = st.selectbox("Filter by priority", priorities)
    rows = worklist if choice == "All" else [r for r in worklist if r["priority"] == choice]

    df = pd.DataFrame(rows)[
        ["member_id", "name", "age", "risk_score", "open_gaps", "gap_measures", "priority"]
    ].rename(columns={
        "member_id": "Member ID", "name": "Name", "age": "Age",
        "risk_score": "Risk", "open_gaps": "Open Gaps",
        "gap_measures": "Gap Measures", "priority": "Priority",
    })
    st.dataframe(df, hide_index=True, use_container_width=True,
                 column_config={"Risk": st.column_config.ProgressColumn(
                     "Risk", min_value=0.0, max_value=1.0, format="%.2f")})
    st.caption(f"Showing {len(rows)} of {len(worklist)} members with open gaps. "
               "Open a member in 'Member Drill-Down' for full detail.")


# ── Feature 3: Member Drill-Down ────────────────────────────────────────


def render_member(store, results):
    st.header("Member Drill-Down")
    st.caption("Full transparency into why a member is or isn't compliant.")

    ids = [m.member_id for m in store.members]
    labels = {m.member_id: f"{m.member_id} — {m.first_name} {m.last_name}"
              for m in store.members}
    selected = st.selectbox("Select member", ids, format_func=lambda i: labels[i])

    detail = analytics.member_detail(store, results, selected)
    m = detail["member"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Age", detail["age"])
    c2.metric("Gender", m.gender.value)
    c3.metric("Risk Score", f"{m.risk_score:.2f}")
    c4.metric("Open Gaps", sum(1 for r in detail["results"] if r.is_open_gap))

    conditions = []
    if m.has_diabetes:
        conditions.append("Diabetes")
    if m.has_hypertension:
        conditions.append("Hypertension")
    if m.had_bilateral_mastectomy:
        conditions.append("Bilateral mastectomy")
    if m.in_hospice:
        conditions.append("Hospice")
    st.markdown(f"**Conditions / flags:** {', '.join(conditions) or 'None recorded'}")

    st.subheader("Measure Compliance")
    explain = st.button("🗣️ Explain decisions in plain English")
    for r in detail["results"]:
        color = STATUS_COLORS.get(r.status.value, "#57606a")
        with st.container(border=True):
            top = st.columns([2, 5])
            top[0].markdown(
                f"**{r.measure.value}**<br>"
                f"<span style='color:{color};font-weight:600'>{r.status.value}</span>",
                unsafe_allow_html=True)
            body = f"{r.reason}"
            if r.evidence:
                body += "  \n*Evidence:* " + "; ".join(r.evidence)
            if r.evidence_source and "AI" in r.evidence_source.value:
                body += f"  \n🤖 *Source: {r.evidence_source.value}*"
            top[1].markdown(body)
            if explain:
                from ai.explainer import explain_result
                top[1].caption("💬 " + explain_result(r, m))

    with st.expander("Supporting records (labs, encounters, notes)"):
        if detail["labs"]:
            st.markdown("**Labs**")
            st.dataframe(pd.DataFrame([l.model_dump() for l in detail["labs"]]),
                         hide_index=True, use_container_width=True)
        if detail["encounters"]:
            st.markdown("**Encounters**")
            st.dataframe(pd.DataFrame([e.model_dump() for e in detail["encounters"]]),
                         hide_index=True, use_container_width=True)
        if detail["notes"]:
            st.markdown("**Clinical Notes**")
            for n in detail["notes"]:
                st.info(f"{n.note_date} — {n.author}: {n.text}")
        if not (detail["labs"] or detail["encounters"] or detail["notes"]):
            st.caption("No supporting records on file.")


# ── Feature 4: Clinical Evidence Review (AI → Governance → Rules) ───────


def _eed_open_gaps(store) -> int:
    return sum(1 for r in evaluate_population(store)
               if r.measure == MeasureCode.EED and r.is_open_gap)


def render_evidence_review(store):
    st.header("Clinical Evidence Review")
    st.caption("AI reads clinical notes → Governance validates → Measure Engine decides. "
               "Watch eye-exam (EED) gaps close from evidence buried in free text.")

    method = "LLM (OpenAI)" if _has_api_key() else "Heuristic (offline — no API key set)"
    st.info(f"Extraction mode: **{method}**. "
            "AI only *proposes* evidence; deterministic governance decides admissibility.")

    if st.button("Run AI Evidence Workflow", type="primary"):
        before = _eed_open_gaps(store)
        with st.spinner("Extracting evidence from clinical notes and validating..."):
            records = run_evidence_workflow(store, apply=True)
        after = _eed_open_gaps(store)
        st.session_state["workflow_records"] = records
        st.session_state["eed_before"] = before
        st.session_state["eed_after"] = after

    records = st.session_state.get("workflow_records")
    if not records:
        st.caption("Click the button to run the workflow. (Idempotent — safe to re-run.)")
        return

    before = st.session_state.get("eed_before", 0)
    after = st.session_state.get("eed_after", 0)
    c1, c2, c3 = st.columns(3)
    c1.metric("EED Gaps Before", before)
    c2.metric("EED Gaps After", after)
    c3.metric("Closed by AI", before - after, delta=-(before - after))

    st.subheader("Evidence Trail")
    for rec in records:
        badge = {"Gap closed by AI": "✅", "Blocked by governance": "⛔",
                 "No service found": "▫️"}.get(rec.outcome, "•")
        with st.expander(f"{badge} {rec.member_id} — {rec.member_name} · {rec.outcome}"):
            st.markdown("**1. Original clinical note**")
            st.info(rec.note_text)

            st.markdown(f"**2. AI-extracted evidence** *(method: {rec.evidence.method})*")
            ev = rec.evidence
            st.json({
                "service_detected": ev.service_detected,
                "service_type": ev.service_type,
                "service_date": ev.note_date_str or None,
                "provider": ev.provider,
                "extraction_quality": ev.extraction_quality,
                "rationale": ev.rationale,
            })

            st.markdown("**3. Governance validation (deterministic)**")
            for chk in rec.governance.checks:
                icon = "✅" if chk.passed else "❌"
                st.markdown(f"{icon} **{chk.name}** — {chk.detail}")
            st.markdown(f"**Verdict:** {rec.governance.summary}")


def _has_api_key() -> bool:
    import config
    return bool(config.OPENAI_API_KEY)


# ── Feature 5: Ask ClearGap (Semantic Search + RAG) ─────────────────────


def render_ask(kb, store, results):
    from ai.rag import answer_question

    st.header("Ask ClearGap")
    st.caption("Natural-language questions grounded in measure specs and member data. "
               f"Retriever mode: **{kb.mode}** · "
               f"{'LLM answers on' if _has_api_key() else 'offline retrieval (no API key)'}.")

    examples = [
        "What qualifies for diabetic eye exam compliance?",
        "Which members have open diabetes gaps?",
        "What exclusions apply to breast cancer screening?",
        "How is controlling high blood pressure measured?",
    ]
    cols = st.columns(2)
    for i, ex in enumerate(examples):
        if cols[i % 2].button(ex, use_container_width=True):
            st.session_state["ask_q"] = ex

    question = st.text_input("Your question", value=st.session_state.get("ask_q", ""))
    if not question:
        st.caption("Type a question or pick an example above.")
        return

    with st.spinner("Retrieving and answering..."):
        ans = answer_question(question, kb, store, results)

    route_color = "#2563eb" if ans.route == "Semantic" else "#1a7f37"
    st.markdown(f"<span style='background:{route_color};color:white;padding:2px 8px;"
                f"border-radius:6px;font-size:0.8em'>Route: {ans.route}</span>",
                unsafe_allow_html=True)

    st.markdown("### Answer")
    st.markdown(ans.answer)

    if ans.members:
        st.dataframe(pd.DataFrame(ans.members), hide_index=True, use_container_width=True)

    if ans.sources:
        with st.expander("Sources used"):
            for s in ans.sources:
                st.markdown(f"- `{s}`")
