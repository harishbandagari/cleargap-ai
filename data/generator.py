"""ClearGap AI — Synthetic Data Generator.

Generates a realistic-but-fake health-plan population for the four MVP
HEDIS measures (BCS, CDC, EED, CBP). No PHI — everything here is random.

Design highlight
-----------------
A subset of diabetic eye exams (EED) are written ONLY into unstructured
clinical notes and deliberately omitted from the structured `encounters`
table. Structured data alone will flag these members as having an open
gap; later, the AI Evidence Extraction Agent (Step 4) can read the note,
recover the service, and — after governance validation — close the gap.
That is the core "why AI?" demonstration of this project.

Run:
    python data/generator.py
"""

import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

# Allow running as `python data/generator.py`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from validation.schemas import (
    ClinicalNote,
    Encounter,
    Gender,
    LabResult,
    LabTest,
    Member,
    ServiceType,
)

random.seed(config.RANDOM_SEED)

MEASURE_END = date(config.MEASUREMENT_YEAR, 12, 31)
MEASURE_START = date(config.MEASUREMENT_YEAR, 1, 1)

FIRST_NAMES_F = ["Mary", "Patricia", "Linda", "Barbara", "Susan", "Jessica",
                 "Sarah", "Karen", "Nancy", "Lisa", "Betty", "Margaret",
                 "Sandra", "Ashley", "Dorothy", "Kimberly", "Donna", "Carol"]
FIRST_NAMES_M = ["James", "Robert", "John", "Michael", "David", "William",
                 "Richard", "Joseph", "Thomas", "Charles", "Daniel", "Matthew",
                 "Anthony", "Mark", "Donald", "Steven", "Paul", "Andrew"]
LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
              "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez",
              "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore",
              "Patel", "Nguyen", "Kim", "Chen", "Singh", "Khan"]
EYE_CLINICS = ["VisionCare Clinic", "ClearSight Optometry", "Metro Eye Associates",
               "Riverside Ophthalmology", "Downtown Vision Center"]
PROVIDERS = ["Dr. Adams", "Dr. Bell", "Dr. Cole", "Dr. Diaz", "Dr. Evans",
             "Dr. Foster", "Dr. Green", "Dr. Hayes"]


def _random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, max(delta, 0)))


def _dob_for_age(age: int) -> date:
    """Birthdate so the member is `age` as of the measurement-year end."""
    birth_year = config.MEASUREMENT_YEAR - age
    return date(birth_year, random.randint(1, 12), random.randint(1, 28))


def _pick_age() -> int:
    """Age distribution weighted toward older adults (more chronic disease)."""
    band = random.choices(
        population=[(18, 39), (40, 49), (50, 64), (65, 74), (75, 85)],
        weights=[0.20, 0.18, 0.30, 0.20, 0.12],
    )[0]
    return random.randint(*band)


# ── Generators ─────────────────────────────────────────────────────────


def generate_members() -> list[Member]:
    members: list[Member] = []
    for i in range(1, config.N_MEMBERS + 1):
        gender = random.choices([Gender.FEMALE, Gender.MALE], weights=[0.52, 0.48])[0]
        age = _pick_age()
        first = random.choice(FIRST_NAMES_F if gender == Gender.FEMALE else FIRST_NAMES_M)

        has_diabetes = random.random() < 0.22
        has_hypertension = random.random() < 0.33
        # Older + chronic conditions => higher synthetic risk
        risk = 0.1 + 0.4 * (age / 85) + 0.2 * has_diabetes + 0.2 * has_hypertension
        risk = round(min(risk + random.uniform(-0.05, 0.05), 1.0), 2)

        members.append(Member(
            member_id=f"MBR-{i:04d}",
            first_name=first,
            last_name=random.choice(LAST_NAMES),
            gender=gender,
            date_of_birth=_dob_for_age(age),
            has_diabetes=has_diabetes,
            has_hypertension=has_hypertension,
            had_bilateral_mastectomy=(gender == Gender.FEMALE and age >= 50 and random.random() < 0.04),
            in_hospice=random.random() < 0.02,
            risk_score=max(risk, 0.0),
            enrollment_start=date(config.MEASUREMENT_YEAR - 1, 1, 1),
        ))
    return members


def generate_clinical_data(members: list[Member]):
    """Return (labs, encounters, notes). Builds in realistic gaps."""
    labs: list[LabResult] = []
    encounters: list[Encounter] = []
    notes: list[ClinicalNote] = []

    lab_n = enc_n = note_n = 0

    for m in members:
        age = config.MEASUREMENT_YEAR - m.date_of_birth.year

        # ── CDC: HbA1c lab for diabetics (~75% tested) ──────────────
        if m.has_diabetes and random.random() < 0.75:
            lab_n += 1
            labs.append(LabResult(
                lab_id=f"LAB-{lab_n:05d}",
                member_id=m.member_id,
                test_name=LabTest.HBA1C,
                value=round(random.uniform(5.5, 11.0), 1),
                unit="%",
                result_date=_random_date(MEASURE_START, MEASURE_END),
            ))

        # ── EED: diabetic eye exam — three buckets ──────────────────
        # structured (claim) | note-only (AI case) | none (true gap)
        if m.has_diabetes:
            bucket = random.choices(
                ["structured", "note_only", "none"], weights=[0.40, 0.30, 0.30]
            )[0]
            exam_date = _random_date(MEASURE_START, MEASURE_END)
            if bucket == "structured":
                enc_n += 1
                encounters.append(Encounter(
                    encounter_id=f"ENC-{enc_n:05d}",
                    member_id=m.member_id,
                    service_type=ServiceType.RETINAL_EYE_EXAM,
                    service_date=exam_date,
                    provider=random.choice(EYE_CLINICS),
                ))
            elif bucket == "note_only":
                note_n += 1
                clinic = random.choice(EYE_CLINICS)
                notes.append(ClinicalNote(
                    note_id=f"NOTE-{note_n:05d}",
                    member_id=m.member_id,
                    note_date=exam_date,
                    author=random.choice(PROVIDERS),
                    text=_eye_exam_note(m.first_name, clinic, exam_date),
                ))

        # ── BCS: mammogram for women 50–74 (2-year lookback) ────────
        if m.gender == Gender.FEMALE and 50 <= age <= 74 and not m.had_bilateral_mastectomy:
            if random.random() < 0.70:
                enc_n += 1
                # 2-year lookback window
                lookback_start = MEASURE_END - timedelta(days=730)
                encounters.append(Encounter(
                    encounter_id=f"ENC-{enc_n:05d}",
                    member_id=m.member_id,
                    service_type=ServiceType.MAMMOGRAM,
                    service_date=_random_date(lookback_start, MEASURE_END),
                    provider=random.choice(PROVIDERS),
                ))

        # ── CBP: BP readings for hypertensives ──────────────────────
        if m.has_hypertension and random.random() < 0.85:
            controlled = random.random() < 0.60
            systolic = random.randint(118, 138) if controlled else random.randint(141, 168)
            diastolic = random.randint(70, 88) if controlled else random.randint(91, 104)
            enc_n += 1
            encounters.append(Encounter(
                encounter_id=f"ENC-{enc_n:05d}",
                member_id=m.member_id,
                service_type=ServiceType.BP_READING,
                service_date=_random_date(MEASURE_START, MEASURE_END),
                systolic=systolic,
                diastolic=diastolic,
                provider=random.choice(PROVIDERS),
            ))

    # ── Distractor notes: routine visits with NO eye exam ───────────
    # These force the AI (Step 4) to discriminate rather than match
    # any note to an eye exam. They are "true negatives".
    for m in random.sample(members, k=15):
        note_n += 1
        notes.append(ClinicalNote(
            note_id=f"NOTE-{note_n:05d}",
            member_id=m.member_id,
            note_date=_random_date(MEASURE_START, MEASURE_END),
            author=random.choice(PROVIDERS),
            text=_general_note(m.first_name),
        ))

    return labs, encounters, notes


def _general_note(name: str) -> str:
    """Routine visit notes that contain NO eye exam (true negatives)."""
    templates = [
        f"{name} presented for an annual wellness visit. Vitals stable. "
        f"Discussed diet and exercise. No acute concerns.",
        f"Follow-up for seasonal allergies. Prescribed antihistamine. "
        f"{name} to return if symptoms persist.",
        f"{name} seen for lower back pain after lifting. Advised rest and "
        f"OTC analgesics. Physical therapy referral provided.",
        f"Medication review completed for {name}. Refilled current "
        f"prescriptions. Reviewed adherence; no changes needed.",
        f"{name} reports mild cough and congestion. Likely viral URI. "
        f"Supportive care recommended.",
    ]
    return random.choice(templates)


def _eye_exam_note(name: str, clinic: str, exam_date: date) -> str:
    """Varied free-text phrasings of a completed retinal eye exam."""
    d = exam_date.strftime("%B %d, %Y")
    templates = [
        f"{name} completed a dilated retinal eye examination at {clinic} on {d}. "
        f"No signs of diabetic retinopathy noted. Follow-up in 12 months.",
        f"Patient seen at {clinic} on {d} for annual diabetic eye screening. "
        f"Fundus exam performed; retina appears healthy.",
        f"Ophthalmology note ({d}): retinal exam with dilation done at {clinic}. "
        f"Mild background changes, continue current diabetes management.",
        f"On {d}, {name} underwent a comprehensive eye exam including dilated "
        f"fundoscopy at {clinic}. Diabetic retinopathy screening negative.",
    ]
    return random.choice(templates)


# ── Serialization ──────────────────────────────────────────────────────


def _write_csv(path: Path, rows: list[dict]):
    if not rows:
        path.write_text("")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: _scalar(v) for k, v in r.items()})


def _scalar(v):
    if isinstance(v, date):
        return v.isoformat()
    if hasattr(v, "value"):  # Enum
        return v.value
    return v


def main():
    config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    members = generate_members()
    labs, encounters, notes = generate_clinical_data(members)

    _write_csv(config.RAW_DATA_DIR / "members.csv", [m.model_dump() for m in members])
    _write_csv(config.RAW_DATA_DIR / "labs.csv", [l.model_dump() for l in labs])
    _write_csv(config.RAW_DATA_DIR / "encounters.csv", [e.model_dump() for e in encounters])

    notes_path = config.RAW_DATA_DIR / "clinical_notes.json"
    notes_path.write_text(json.dumps(
        [{**n.model_dump(), "note_date": n.note_date.isoformat()} for n in notes],
        indent=2,
    ))

    # ── Summary ─────────────────────────────────────────────────────
    diabetics = [m for m in members if m.has_diabetes]
    hypertensives = [m for m in members if m.has_hypertension]
    eye_keywords = ("retinal", "fundus", "eye exam", "eye screening", "fundoscopy")
    eye_notes = [n for n in notes if any(k in n.text.lower() for k in eye_keywords)]
    distractor_notes = len(notes) - len(eye_notes)

    print("ClearGap AI — synthetic dataset generated")
    print("=" * 48)
    print(f"  Members:               {len(members)}")
    print(f"   • diabetic:           {len(diabetics)}")
    print(f"   • hypertensive:       {len(hypertensives)}")
    print(f"   • in hospice:         {sum(m.in_hospice for m in members)}")
    print(f"  Lab results:           {len(labs)}  (HbA1c)")
    print(f"  Encounters:            {len(encounters)}")
    print(f"  Clinical notes:        {len(notes)}")
    print(f"   • eye-exam notes:     {len(eye_notes)}  (AI gap-closing cases)")
    print(f"   • distractor notes:   {distractor_notes}  (true negatives)")
    print("=" * 48)
    print(f"  Written to: {config.RAW_DATA_DIR}")
    print("\n  The eye-exam notes are services missing from structured claims —")
    print("  the AI Evidence Extraction Agent (Step 4) will recover them.")


if __name__ == "__main__":
    main()
