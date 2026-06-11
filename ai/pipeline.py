"""ClearGap AI — Evidence Workflow Orchestrator (Step 6).

Ties the AI and rules layers together for the EED measure:

    1. Find diabetic members with an OPEN eye-exam gap who have clinical notes.
    2. Run the Evidence Extraction Agent (AI) on each note.
    3. Run the Governance Validation Engine (rules) on the proposed evidence.
    4. If admitted, inject a structured encounter into the DataStore so the
       Measure Engine re-evaluates and closes the gap.

The whole chain is recorded for the Clinical Evidence Review UI (Feature 4).
"""

from pydantic import BaseModel

from ai.evidence_extractor import ExtractedEvidence, extract_from_note
from engine.measure_engine import (
    MEASURE_END,
    MEASURE_START,
    evaluate_eed,
)
from engine.models import ComplianceStatus
from governance.validator import GovernanceResult, validate_evidence
from ingestion.loader import DataStore
from validation.schemas import Encounter, ServiceType

_AI_ENCOUNTER_START = 90000


class WorkflowRecord(BaseModel):
    member_id: str
    member_name: str
    note_id: str
    note_text: str
    evidence: ExtractedEvidence
    governance: GovernanceResult
    outcome: str  # "Gap closed by AI" | "Blocked by governance" | "No service found"


def _has_eye_exam_encounter(store: DataStore, member_id: str) -> bool:
    return any(e.service_type == ServiceType.RETINAL_EYE_EXAM
               and MEASURE_START <= e.service_date <= MEASURE_END
               for e in store.encounters_for(member_id))


def run_evidence_workflow(store: DataStore, apply: bool = True) -> list[WorkflowRecord]:
    """Process all eligible diabetic members with notes; optionally inject evidence."""
    records: list[WorkflowRecord] = []
    counter = _AI_ENCOUNTER_START

    for member in store.members:
        # Only diabetics with notes are candidates for the EED note-recovery flow.
        if not member.has_diabetes:
            continue
        notes = store.notes_for(member.member_id)
        if not notes:
            continue
        # Skip if the gap is already closed (idempotent re-runs).
        eed = evaluate_eed(member, store)
        if eed.status != ComplianceStatus.NON_COMPLIANT:
            continue

        for note in notes:
            evidence = extract_from_note(note)
            governance = validate_evidence(evidence, member)

            if not evidence.service_detected:
                outcome = "No service found"
            elif governance.admitted:
                outcome = "Gap closed by AI"
            else:
                outcome = "Blocked by governance"

            records.append(WorkflowRecord(
                member_id=member.member_id,
                member_name=f"{member.first_name} {member.last_name}",
                note_id=note.note_id,
                note_text=note.text,
                evidence=evidence,
                governance=governance,
                outcome=outcome,
            ))

            if apply and governance.admitted and not _has_eye_exam_encounter(store, member.member_id):
                counter += 1
                store.add_encounter(Encounter(
                    encounter_id=f"ENC-{counter:05d}",
                    member_id=member.member_id,
                    service_type=ServiceType.RETINAL_EYE_EXAM,
                    service_date=evidence.service_date,
                    # "note" in provider → engine tags evidence as AI-extracted
                    provider=f"{evidence.provider or 'Eye Clinic'} (clinical note)",
                ))
                break  # gap closed; no need to process more notes for this member

    return records
