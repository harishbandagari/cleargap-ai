"""ClearGap AI — Result models shared across the engine and UI."""

from enum import Enum

from pydantic import BaseModel, Field


class MeasureCode(str, Enum):
    BCS = "BCS"  # Breast Cancer Screening
    CDC = "CDC"  # Diabetes HbA1c Testing
    EED = "EED"  # Diabetic Eye Exam
    CBP = "CBP"  # Controlling High Blood Pressure


MEASURE_NAMES = {
    MeasureCode.BCS: "Breast Cancer Screening",
    MeasureCode.CDC: "Diabetes HbA1c Testing",
    MeasureCode.EED: "Diabetic Eye Exam",
    MeasureCode.CBP: "Controlling High Blood Pressure",
}


class ComplianceStatus(str, Enum):
    COMPLIANT = "Compliant"          # eligible + numerator met
    NON_COMPLIANT = "Non-Compliant"  # eligible, not met  → OPEN GAP
    EXCLUDED = "Excluded"            # eligible by condition but excluded
    NOT_ELIGIBLE = "Not Eligible"    # not in the denominator


class EvidenceSource(str, Enum):
    CLAIM = "Structured Claim"
    LAB = "Lab Result"
    CLINICAL_NOTE = "Clinical Note (AI-extracted)"


class MeasureResult(BaseModel):
    """The deterministic engine's verdict for one member on one measure."""

    member_id: str
    measure: MeasureCode
    status: ComplianceStatus
    reason: str = Field(..., description="Short, human-readable rationale")
    evidence: list[str] = Field(default_factory=list)
    evidence_source: EvidenceSource | None = None
    explanation: str | None = None  # filled by the Explainability Assistant (Step 8)

    @property
    def is_open_gap(self) -> bool:
        return self.status == ComplianceStatus.NON_COMPLIANT

    @property
    def in_denominator(self) -> bool:
        return self.status != ComplianceStatus.NOT_ELIGIBLE
