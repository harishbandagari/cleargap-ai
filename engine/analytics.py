"""ClearGap AI — Analytics & aggregation over engine results.

Turns the flat list of MeasureResult objects into the shapes the UI needs:
population metrics, per-measure compliance rates, gap distribution, a
prioritized worklist, and a per-member detail bundle.
"""

from datetime import date

from engine.measure_engine import age_as_of
from engine.models import (
    MEASURE_NAMES,
    ComplianceStatus,
    MeasureCode,
    MeasureResult,
)
from ingestion.loader import DataStore


def population_summary(results: list[MeasureResult]) -> dict:
    """Top-line metrics + per-measure compliance for the dashboard."""
    open_gaps = [r for r in results if r.is_open_gap]
    members_with_gaps = {r.member_id for r in open_gaps}

    per_measure = []
    for mc in MeasureCode:
        rs = [r for r in results if r.measure == mc]
        denom = [r for r in rs if r.status in
                 (ComplianceStatus.COMPLIANT, ComplianceStatus.NON_COMPLIANT)]
        compliant = [r for r in denom if r.status == ComplianceStatus.COMPLIANT]
        rate = round(len(compliant) / len(denom) * 100, 1) if denom else 0.0
        per_measure.append({
            "measure": mc.value,
            "name": MEASURE_NAMES[mc],
            "denominator": len(denom),
            "compliant": len(compliant),
            "open_gaps": len(denom) - len(compliant),
            "excluded": sum(1 for r in rs if r.status == ComplianceStatus.EXCLUDED),
            "compliance_rate": rate,
        })

    return {
        "total_members": len({r.member_id for r in results}),
        "total_open_gaps": len(open_gaps),
        "members_with_gaps": len(members_with_gaps),
        "per_measure": per_measure,
        "gap_distribution": {m["measure"]: m["open_gaps"] for m in per_measure},
    }


def build_worklist(store: DataStore, results: list[MeasureResult]) -> list[dict]:
    """One row per member with an open gap, ranked by priority.

    Priority score (deterministic): open-gap count, synthetic risk score, and age.
    """
    gaps_by_member: dict[str, list[MeasureResult]] = {}
    for r in results:
        if r.is_open_gap:
            gaps_by_member.setdefault(r.member_id, []).append(r)

    rows = []
    for member_id, gaps in gaps_by_member.items():
        m = store.member(member_id)
        if not m:
            continue
        age = age_as_of(m.date_of_birth)
        score = len(gaps) * 10 + m.risk_score * 5 + (age / 85) * 2
        rows.append({
            "member_id": member_id,
            "name": f"{m.first_name} {m.last_name}",
            "age": age,
            "risk_score": m.risk_score,
            "open_gaps": len(gaps),
            "gap_measures": ", ".join(sorted(g.measure.value for g in gaps)),
            "priority_score": round(score, 2),
            "priority": _priority_label(score),
        })
    rows.sort(key=lambda r: r["priority_score"], reverse=True)
    return rows


def _priority_label(score: float) -> str:
    if score >= 25:
        return "High"
    if score >= 15:
        return "Medium"
    return "Low"


def member_detail(store: DataStore, results: list[MeasureResult], member_id: str) -> dict:
    """Everything the drill-down view needs for one member."""
    m = store.member(member_id)
    if not m:
        return {}
    member_results = [r for r in results if r.member_id == member_id]
    return {
        "member": m,
        "age": age_as_of(m.date_of_birth),
        "results": member_results,
        "labs": store.labs_for(member_id),
        "encounters": store.encounters_for(member_id),
        "notes": store.notes_for(member_id),
    }


def results_table(results: list[MeasureResult]) -> list[dict]:
    """Flat rows for display/export."""
    return [{
        "member_id": r.member_id,
        "measure": r.measure.value,
        "status": r.status.value,
        "reason": r.reason,
        "evidence": "; ".join(r.evidence),
    } for r in results]
