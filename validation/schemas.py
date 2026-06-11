"""ClearGap AI — Pydantic Schemas for Healthcare Data Validation.

Every synthetic record flows through these schemas before entering the
system. This mirrors a real principle: validate at the gate so bad data
never reaches the measure engine or the AI.
"""

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field, field_validator


# ── Enums ──────────────────────────────────────────────────────────────


class Gender(str, Enum):
    MALE = "M"
    FEMALE = "F"


class ServiceType(str, Enum):
    """Claims-like clinical services relevant to our four measures."""

    MAMMOGRAM = "Mammogram"            # BCS
    RETINAL_EYE_EXAM = "RetinalEyeExam"  # EED
    BP_READING = "BloodPressureReading"  # CBP


class LabTest(str, Enum):
    HBA1C = "HbA1c"  # CDC


# ── Core Records ───────────────────────────────────────────────────────


class Member(BaseModel):
    """A validated synthetic health-plan member."""

    member_id: str = Field(..., pattern=r"^MBR-\d{4}$")
    first_name: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=50)
    gender: Gender
    date_of_birth: date
    # Conditions (drive measure denominators)
    has_diabetes: bool = False
    has_hypertension: bool = False
    # Exclusions
    had_bilateral_mastectomy: bool = False  # excludes from BCS
    in_hospice: bool = False                # excludes from all measures
    # Synthetic, NOT ML-generated (see requirements)
    risk_score: float = Field(..., ge=0.0, le=1.0)
    enrollment_start: date

    @field_validator("date_of_birth", "enrollment_start", mode="before")
    @classmethod
    def parse_date(cls, v):
        if isinstance(v, str):
            return date.fromisoformat(v)
        return v


class LabResult(BaseModel):
    """A structured lab result (e.g., HbA1c)."""

    lab_id: str = Field(..., pattern=r"^LAB-\d{5}$")
    member_id: str = Field(..., pattern=r"^MBR-\d{4}$")
    test_name: LabTest
    value: float = Field(..., ge=0.0)
    unit: str
    result_date: date

    @field_validator("result_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        if isinstance(v, str):
            return date.fromisoformat(v)
        return v


class Encounter(BaseModel):
    """A structured claims-like service encounter."""

    encounter_id: str = Field(..., pattern=r"^ENC-\d{5}$")
    member_id: str = Field(..., pattern=r"^MBR-\d{4}$")
    service_type: ServiceType
    service_date: date
    # Only populated for BP readings
    systolic: int | None = Field(default=None, ge=40, le=300)
    diastolic: int | None = Field(default=None, ge=20, le=200)
    provider: str

    @field_validator("service_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        if isinstance(v, str):
            return date.fromisoformat(v)
        return v


class ClinicalNote(BaseModel):
    """An unstructured clinical note (the AI extraction target).

    Some services intentionally appear ONLY here and not in structured
    encounters — that is what makes AI evidence extraction valuable.
    """

    note_id: str = Field(..., pattern=r"^NOTE-\d{5}$")
    member_id: str = Field(..., pattern=r"^MBR-\d{4}$")
    note_date: date
    author: str
    text: str = Field(..., min_length=10)

    @field_validator("note_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        if isinstance(v, str):
            return date.fromisoformat(v)
        return v
