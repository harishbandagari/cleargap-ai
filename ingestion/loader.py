"""ClearGap AI — Data Loader.

Reads the synthetic raw files, validates each record through the Pydantic
schemas, and exposes an in-memory DataStore the rest of the system queries.

The DataStore is intentionally mutable: the AI Evidence Extraction workflow
(Step 4/6) can inject newly-recovered encounters (e.g., an eye exam found in
a clinical note) so the measure engine re-evaluates with the new evidence.
"""

import csv
import json
from collections import defaultdict

import config
from validation.schemas import (
    ClinicalNote,
    Encounter,
    LabResult,
    Member,
)


class DataStore:
    """In-memory, validated view of the synthetic population."""

    def __init__(self) -> None:
        self.members: list[Member] = []
        self.labs: list[LabResult] = []
        self.encounters: list[Encounter] = []
        self.notes: list[ClinicalNote] = []
        self._member_index: dict[str, Member] = {}
        self._labs_by_member: dict[str, list[LabResult]] = defaultdict(list)
        self._encounters_by_member: dict[str, list[Encounter]] = defaultdict(list)
        self._notes_by_member: dict[str, list[ClinicalNote]] = defaultdict(list)

    # ── Loading ─────────────────────────────────────────────────────
    def load(self) -> "DataStore":
        self.members = [Member(**row) for row in _read_csv(config.RAW_DATA_DIR / "members.csv")]
        self.labs = [LabResult(**row) for row in _read_csv(config.RAW_DATA_DIR / "labs.csv")]
        self.encounters = [Encounter(**_clean_encounter(row))
                           for row in _read_csv(config.RAW_DATA_DIR / "encounters.csv")]
        notes_raw = json.loads((config.RAW_DATA_DIR / "clinical_notes.json").read_text())
        self.notes = [ClinicalNote(**row) for row in notes_raw]
        self._reindex()
        return self

    def _reindex(self) -> None:
        self._member_index = {m.member_id: m for m in self.members}
        self._labs_by_member = defaultdict(list)
        self._encounters_by_member = defaultdict(list)
        self._notes_by_member = defaultdict(list)
        for lab in self.labs:
            self._labs_by_member[lab.member_id].append(lab)
        for enc in self.encounters:
            self._encounters_by_member[enc.member_id].append(enc)
        for note in self.notes:
            self._notes_by_member[note.member_id].append(note)

    # ── Accessors ───────────────────────────────────────────────────
    def member(self, member_id: str) -> Member | None:
        return self._member_index.get(member_id)

    def labs_for(self, member_id: str) -> list[LabResult]:
        return self._labs_by_member.get(member_id, [])

    def encounters_for(self, member_id: str) -> list[Encounter]:
        return self._encounters_by_member.get(member_id, [])

    def notes_for(self, member_id: str) -> list[ClinicalNote]:
        return self._notes_by_member.get(member_id, [])

    # ── Mutation (used after AI evidence extraction) ────────────────
    def add_encounter(self, encounter: Encounter) -> None:
        """Inject a newly-recovered encounter and re-index."""
        self.encounters.append(encounter)
        self._encounters_by_member[encounter.member_id].append(encounter)


def _read_csv(path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python data/generator.py` first."
        )
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _clean_encounter(row: dict) -> dict:
    """CSV stores empty strings for null systolic/diastolic; convert to None."""
    cleaned = dict(row)
    for k in ("systolic", "diastolic"):
        if cleaned.get(k) in ("", None):
            cleaned[k] = None
    return cleaned


def load_datastore() -> DataStore:
    return DataStore().load()
