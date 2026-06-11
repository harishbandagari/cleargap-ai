"""ClearGap AI — HEDIS Measure Engine (Component 1, deterministic).

Pure rule logic. Given a member and their clinical data, it decides:

    Compliant | Non-Compliant (open gap) | Excluded | Not Eligible

for each of the four MVP measures. NO AI is involved here — same input,
same output, every time. This is the auditable heart of the product.

Measure logic follows the simplified specs in data/measure_specs/.
"""

from datetime import date, timedelta

import config
from engine.models import (
    ComplianceStatus,
    EvidenceSource,
    MeasureCode,
    MeasureResult,
)
from ingestion.loader import DataStore
from validation.schemas import Gender, LabTest, Member, ServiceType

MEASURE_END = date(config.MEASUREMENT_YEAR, 12, 31)
MEASURE_START = date(config.MEASUREMENT_YEAR, 1, 1)
BCS_LOOKBACK_DAYS = 730  # 2-year window for mammogram


def age_as_of(dob: date, ref: date = MEASURE_END) -> int:
    return ref.year - dob.year - ((ref.month, ref.day) < (dob.month, dob.day))


def _in_measurement_year(d: date) -> bool:
    return MEASURE_START <= d <= MEASURE_END


# ── Individual measures ─────────────────────────────────────────────────


def evaluate_bcs(member: Member, store: DataStore) -> MeasureResult:
    """Breast Cancer Screening: women 50–74, mammogram within 2 years."""
    age = age_as_of(member.date_of_birth)
    eligible = member.gender == Gender.FEMALE and 50 <= age <= 74

    if not eligible:
        return MeasureResult(member_id=member.member_id, measure=MeasureCode.BCS,
                             status=ComplianceStatus.NOT_ELIGIBLE,
                             reason="Not in denominator (female age 50–74 required).")

    if member.in_hospice:
        return _excluded(member, MeasureCode.BCS, "Member in hospice.")
    if member.had_bilateral_mastectomy:
        return _excluded(member, MeasureCode.BCS, "Bilateral mastectomy in history.")

    lookback_start = MEASURE_END - timedelta(days=BCS_LOOKBACK_DAYS)
    mammograms = [e for e in store.encounters_for(member.member_id)
                  if e.service_type == ServiceType.MAMMOGRAM
                  and lookback_start <= e.service_date <= MEASURE_END]
    if mammograms:
        latest = max(mammograms, key=lambda e: e.service_date)
        return _compliant(member, MeasureCode.BCS,
                          f"Mammogram on {latest.service_date.isoformat()}.",
                          [f"Mammogram on {latest.service_date.isoformat()} ({latest.provider})"],
                          EvidenceSource.CLAIM)
    return _open_gap(member, MeasureCode.BCS,
                     "No mammogram in the 2-year window.")


def evaluate_cdc(member: Member, store: DataStore) -> MeasureResult:
    """Diabetes HbA1c testing: diabetics 18–75, HbA1c during measurement year."""
    age = age_as_of(member.date_of_birth)
    eligible = member.has_diabetes and 18 <= age <= 75

    if not eligible:
        return MeasureResult(member_id=member.member_id, measure=MeasureCode.CDC,
                             status=ComplianceStatus.NOT_ELIGIBLE,
                             reason="Not in denominator (diabetic age 18–75 required).")
    if member.in_hospice:
        return _excluded(member, MeasureCode.CDC, "Member in hospice.")

    tests = [l for l in store.labs_for(member.member_id)
             if l.test_name == LabTest.HBA1C and _in_measurement_year(l.result_date)]
    if tests:
        latest = max(tests, key=lambda l: l.result_date)
        return _compliant(member, MeasureCode.CDC,
                          f"HbA1c on {latest.result_date.isoformat()} ({latest.value}%).",
                          [f"HbA1c {latest.value}% on {latest.result_date.isoformat()}"],
                          EvidenceSource.LAB)
    return _open_gap(member, MeasureCode.CDC,
                     "No HbA1c test during the measurement year.")


def evaluate_eed(member: Member, store: DataStore) -> MeasureResult:
    """Diabetic eye exam: diabetics 18–75, retinal/dilated exam in measurement year.

    Note: the exam may be a structured claim OR an AI-recovered encounter
    injected from a clinical note (Step 6).
    """
    age = age_as_of(member.date_of_birth)
    eligible = member.has_diabetes and 18 <= age <= 75

    if not eligible:
        return MeasureResult(member_id=member.member_id, measure=MeasureCode.EED,
                             status=ComplianceStatus.NOT_ELIGIBLE,
                             reason="Not in denominator (diabetic age 18–75 required).")
    if member.in_hospice:
        return _excluded(member, MeasureCode.EED, "Member in hospice.")

    exams = [e for e in store.encounters_for(member.member_id)
             if e.service_type == ServiceType.RETINAL_EYE_EXAM
             and _in_measurement_year(e.service_date)]
    if exams:
        latest = max(exams, key=lambda e: e.service_date)
        # Mark AI-sourced evidence distinctly (provider tag set in Step 6)
        source = (EvidenceSource.CLINICAL_NOTE
                  if "note" in (latest.provider or "").lower()
                  else EvidenceSource.CLAIM)
        return _compliant(member, MeasureCode.EED,
                          f"Retinal eye exam on {latest.service_date.isoformat()}.",
                          [f"Eye exam on {latest.service_date.isoformat()} ({latest.provider})"],
                          source)
    return _open_gap(member, MeasureCode.EED,
                     "No documented eye exam during the measurement year.")


def evaluate_cbp(member: Member, store: DataStore) -> MeasureResult:
    """Controlling high blood pressure: hypertensives 18–85, last reading < 140/90."""
    age = age_as_of(member.date_of_birth)
    eligible = member.has_hypertension and 18 <= age <= 85

    if not eligible:
        return MeasureResult(member_id=member.member_id, measure=MeasureCode.CBP,
                             status=ComplianceStatus.NOT_ELIGIBLE,
                             reason="Not in denominator (hypertensive age 18–85 required).")
    if member.in_hospice:
        return _excluded(member, MeasureCode.CBP, "Member in hospice.")

    readings = [e for e in store.encounters_for(member.member_id)
                if e.service_type == ServiceType.BP_READING
                and e.systolic is not None and e.diastolic is not None
                and _in_measurement_year(e.service_date)]
    if not readings:
        return _open_gap(member, MeasureCode.CBP,
                         "No blood-pressure reading during the measurement year.")

    latest = max(readings, key=lambda e: e.service_date)
    controlled = latest.systolic < 140 and latest.diastolic < 90
    bp = f"{latest.systolic}/{latest.diastolic} mmHg on {latest.service_date.isoformat()}"
    if controlled:
        return _compliant(member, MeasureCode.CBP, f"BP controlled: {bp}.",
                          [f"Most recent BP {bp}"], EvidenceSource.CLAIM)
    return _open_gap(member, MeasureCode.CBP, f"BP not controlled: {bp}.")


# ── Orchestration ───────────────────────────────────────────────────────

MEASURE_FUNCS = {
    MeasureCode.BCS: evaluate_bcs,
    MeasureCode.CDC: evaluate_cdc,
    MeasureCode.EED: evaluate_eed,
    MeasureCode.CBP: evaluate_cbp,
}


def evaluate_member(member: Member, store: DataStore) -> list[MeasureResult]:
    return [func(member, store) for func in MEASURE_FUNCS.values()]


def evaluate_population(store: DataStore) -> list[MeasureResult]:
    results: list[MeasureResult] = []
    for member in store.members:
        results.extend(evaluate_member(member, store))
    return results


# ── Result constructors ─────────────────────────────────────────────────


def _compliant(member, measure, reason, evidence, source):
    return MeasureResult(member_id=member.member_id, measure=measure,
                         status=ComplianceStatus.COMPLIANT, reason=reason,
                         evidence=evidence, evidence_source=source)


def _open_gap(member, measure, reason):
    return MeasureResult(member_id=member.member_id, measure=measure,
                         status=ComplianceStatus.NON_COMPLIANT, reason=reason)


def _excluded(member, measure, reason):
    return MeasureResult(member_id=member.member_id, measure=measure,
                         status=ComplianceStatus.EXCLUDED, reason=reason)
