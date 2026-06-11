"""ClearGap AI — Governance Validation Engine (Component 2, deterministic).

The gate between AI-proposed evidence and the compliance decision. The
Evidence Extraction Agent (Step 4) *proposes* that a service happened; this
engine decides whether that proposal is **admissible** — using pure rules,
no AI. Only admitted evidence is allowed to reach the measure engine.

    AI proposes evidence → Governance validates → Measure Engine decides.

Each check is binary and logged, so the whole chain stays auditable.
"""

from datetime import date

from pydantic import BaseModel

import config
from ai.evidence_extractor import ExtractedEvidence
from engine.measure_engine import MEASURE_END, MEASURE_START, age_as_of
from validation.schemas import Member

_QUALITY_RANK = {"None": 0, "Low": 1, "Medium": 2, "High": 3}


class GovernanceCheck(BaseModel):
    name: str
    passed: bool
    detail: str


class GovernanceResult(BaseModel):
    member_id: str
    note_id: str
    admitted: bool
    checks: list[GovernanceCheck]

    @property
    def failed_checks(self) -> list[GovernanceCheck]:
        return [c for c in self.checks if not c.passed]

    @property
    def summary(self) -> str:
        if self.admitted:
            return "Admitted — all governance checks passed."
        reasons = ", ".join(c.name for c in self.failed_checks)
        return f"Blocked — failed: {reasons}."


def validate_evidence(evidence: ExtractedEvidence, member: Member) -> GovernanceResult:
    """Run all deterministic checks on a single piece of AI-extracted evidence."""
    checks = [
        _check_service_detected(evidence),
        _check_extraction_quality(evidence),
        _check_valid_service(evidence),
        _check_measurement_period(evidence),
        _check_eligible_member(member),
        _check_not_excluded(member),
    ]
    admitted = all(c.passed for c in checks)
    return GovernanceResult(
        member_id=evidence.member_id,
        note_id=evidence.note_id,
        admitted=admitted,
        checks=checks,
    )


# ── Individual deterministic checks ─────────────────────────────────────


def _check_service_detected(ev: ExtractedEvidence) -> GovernanceCheck:
    return GovernanceCheck(
        name="Service Detected",
        passed=ev.service_detected,
        detail="An eye exam was reported." if ev.service_detected
        else "No eye exam reported in the note.",
    )


def _check_extraction_quality(ev: ExtractedEvidence) -> GovernanceCheck:
    rank = _QUALITY_RANK.get(ev.extraction_quality, 0)
    minimum = _QUALITY_RANK.get(config.MIN_EXTRACTION_QUALITY, 2)
    return GovernanceCheck(
        name="Extraction Quality",
        passed=rank >= minimum,
        detail=f"Quality '{ev.extraction_quality}' "
               f"(minimum required: '{config.MIN_EXTRACTION_QUALITY}').",
    )


def _check_valid_service(ev: ExtractedEvidence) -> GovernanceCheck:
    ok = ev.service_type == "RetinalEyeExam"
    return GovernanceCheck(
        name="Valid Service",
        passed=ok,
        detail=f"Service type '{ev.service_type}' is "
               f"{'valid for EED.' if ok else 'not valid for EED.'}",
    )


def _check_measurement_period(ev: ExtractedEvidence) -> GovernanceCheck:
    d = ev.service_date
    ok = d is not None and MEASURE_START <= d <= MEASURE_END
    if d is None:
        detail = "No service date extracted; cannot confirm measurement period."
    elif ok:
        detail = f"Service date {d.isoformat()} is within the measurement year."
    else:
        detail = f"Service date {d.isoformat()} is outside the measurement year."
    return GovernanceCheck(name="Measurement Period", passed=ok, detail=detail)


def _check_eligible_member(member: Member) -> GovernanceCheck:
    age = age_as_of(member.date_of_birth)
    ok = member.has_diabetes and 18 <= age <= 75
    return GovernanceCheck(
        name="Eligible Member",
        passed=ok,
        detail="Member is in the EED denominator." if ok
        else "Member is not in the EED denominator.",
    )


def _check_not_excluded(member: Member) -> GovernanceCheck:
    ok = not member.in_hospice
    return GovernanceCheck(
        name="Exclusion Status",
        passed=ok,
        detail="Member is not excluded." if ok else "Member is in hospice (excluded).",
    )
