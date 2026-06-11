"""ClearGap AI — Explainability Assistant (Component 5, AI).

Turns a deterministic compliance decision into a plain-English explanation a
non-technical care manager can read. It is grounded strictly in the structured
facts produced by the measure engine — it never invents clinical conclusions.

LLM mode (when OPENAI_API_KEY is set) phrases it naturally; the deterministic
template fallback keeps the feature working offline and fully reproducible.
"""

import config
from engine.measure_engine import age_as_of
from engine.models import MEASURE_NAMES, ComplianceStatus, MeasureResult
from validation.schemas import Member


def explain_result(result: MeasureResult, member: Member) -> str:
    facts = _facts(result, member)
    if config.OPENAI_API_KEY:
        try:
            return _explain_llm(facts)
        except Exception:
            return _explain_template(facts)
    return _explain_template(facts)


def _facts(result: MeasureResult, member: Member) -> dict:
    return {
        "name": f"{member.first_name} {member.last_name}",
        "age": age_as_of(member.date_of_birth),
        "gender": member.gender.value,
        "measure_code": result.measure.value,
        "measure_name": MEASURE_NAMES[result.measure],
        "status": result.status.value,
        "reason": result.reason,
        "evidence": "; ".join(result.evidence) if result.evidence else "none",
        "has_diabetes": member.has_diabetes,
        "has_hypertension": member.has_hypertension,
        "in_hospice": member.in_hospice,
        "had_bilateral_mastectomy": member.had_bilateral_mastectomy,
    }


# ── Deterministic template (offline, reproducible) ──────────────────────


def _explain_template(f: dict) -> str:
    name, measure = f["name"], f["measure_name"]
    if f["status"] == ComplianceStatus.NOT_ELIGIBLE.value:
        return (f"{name} is not in the {measure} denominator, so this measure does "
                f"not apply. {f['reason']}")
    if f["status"] == ComplianceStatus.EXCLUDED.value:
        return (f"{name} would be evaluated for {measure}, but is excluded. {f['reason']} "
                f"Excluded members are removed from the measure.")
    if f["status"] == ComplianceStatus.COMPLIANT.value:
        return (f"{name} is compliant with {measure}. {f['reason']} "
                f"Supporting evidence: {f['evidence']}.")
    # Non-compliant (open gap)
    return (f"{name} qualifies for {measure} and is not excluded, but the required "
            f"service was not found. {f['reason']} Therefore the care gap remains open.")


# ── LLM mode ────────────────────────────────────────────────────────────

_SYSTEM = """You explain HEDIS quality decisions to non-technical care managers. \
Using ONLY the structured facts provided, write 1–2 plain-English sentences explaining \
why the member has this compliance status. Do not invent any clinical detail not in the \
facts. Do not give medical advice."""


def _explain_llm(facts: dict) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=config.OPENAI_API_KEY)
    resp = client.chat.completions.create(
        model=config.OPENAI_MODEL, temperature=0.2,
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": f"Facts: {facts}"},
        ],
    )
    return resp.choices[0].message.content.strip()
