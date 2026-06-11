"""ClearGap AI — Evidence Extraction Agent (Component 3, AI).

Reads an unstructured clinical note and extracts structured evidence about
whether a retinal/dilated eye exam (EED) was performed — the service that is
frequently documented only in free text, not in structured claims.

This is the genuine "why AI?" use case: a rules engine cannot read prose.

Output is a structured `ExtractedEvidence` object. It is NOT trusted yet —
it must pass the Governance Validation Engine (Step 5) before the measure
engine is allowed to use it.

Modes
-----
- LLM mode (default): uses OpenAI when OPENAI_API_KEY is set.
- Heuristic mode (fallback): keyword + date regex when no key is configured,
  clearly labelled so the demo runs offline without misrepresenting the source.
"""

import json
import re
from datetime import date, datetime

from pydantic import BaseModel, Field

import config
from validation.schemas import ClinicalNote

EYE_EXAM_KEYWORDS = [
    "retinal", "dilated", "fundus", "fundoscopy", "fundoscopic",
    "eye exam", "eye examination", "eye screening", "ophthalmolog",
]


class ExtractedEvidence(BaseModel):
    """Structured evidence proposed by the AI agent from a clinical note."""

    member_id: str
    note_id: str
    service_detected: bool
    service_type: str | None = None        # e.g., "RetinalEyeExam"
    service_date: date | None = None
    provider: str | None = None
    extraction_quality: str = Field(default="None")  # High / Medium / Low / None
    method: str = "llm"                    # "llm" or "heuristic"
    rationale: str = ""

    @property
    def note_date_str(self) -> str:
        return self.service_date.isoformat() if self.service_date else ""


# ── Public API ──────────────────────────────────────────────────────────


def extract_from_note(note: ClinicalNote) -> ExtractedEvidence:
    if config.OPENAI_API_KEY:
        try:
            return _extract_llm(note)
        except Exception as e:  # fall back rather than crash the demo
            ev = _extract_heuristic(note)
            ev.rationale += f" (LLM error, used heuristic: {e})"
            return ev
    return _extract_heuristic(note)


# ── LLM mode ──────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are a clinical documentation specialist supporting HEDIS \
quality review. Read the clinical note and determine whether a RETINAL or DILATED \
EYE EXAM (for diabetic retinopathy screening) was performed.

Return STRICT JSON with these fields:
- service_detected: boolean
- service_type: "RetinalEyeExam" if an eye exam was performed, else null
- service_date: ISO date (YYYY-MM-DD) of the exam if present, else null
- provider: the clinic/provider name if present, else null
- extraction_quality: "High" if explicit and dated, "Medium" if implied or undated, \
"Low" if ambiguous, "None" if no eye exam
- rationale: one short sentence citing the text

Only report a retinal/dilated eye exam. Do NOT infer one from unrelated visits."""


def _extract_llm(note: ClinicalNote) -> ExtractedEvidence:
    from openai import OpenAI

    client = OpenAI(api_key=config.OPENAI_API_KEY)
    resp = client.chat.completions.create(
        model=config.OPENAI_MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Clinical note:\n\"\"\"\n{note.text}\n\"\"\""},
        ],
    )
    data = json.loads(resp.choices[0].message.content)
    return ExtractedEvidence(
        member_id=note.member_id,
        note_id=note.note_id,
        service_detected=bool(data.get("service_detected")),
        service_type=data.get("service_type"),
        service_date=_parse_date(data.get("service_date")),
        provider=data.get("provider"),
        extraction_quality=data.get("extraction_quality", "None"),
        method="llm",
        rationale=data.get("rationale", ""),
    )


# ── Heuristic mode (offline fallback) ──────────────────────────────────────


def _extract_heuristic(note: ClinicalNote) -> ExtractedEvidence:
    text = note.text.lower()
    detected = any(k in text for k in EYE_EXAM_KEYWORDS)
    found_date = _find_date(note.text)
    provider = _find_provider(note.text)

    if detected:
        quality = "High" if found_date else "Medium"
        rationale = "Matched eye-exam keyword in note text."
    else:
        quality = "None"
        rationale = "No eye-exam keyword found."

    return ExtractedEvidence(
        member_id=note.member_id,
        note_id=note.note_id,
        service_detected=detected,
        service_type="RetinalEyeExam" if detected else None,
        service_date=found_date if detected else None,
        provider=provider if detected else None,
        extraction_quality=quality,
        method="heuristic",
        rationale=rationale,
    )


_DATE_PATTERNS = ["%B %d, %Y", "%b %d, %Y", "%Y-%m-%d", "%m/%d/%Y"]
_MONTH_RE = re.compile(
    r"([A-Z][a-z]+ \d{1,2}, \d{4})|(\d{4}-\d{2}-\d{2})|(\d{1,2}/\d{1,2}/\d{4})")


def _find_date(text: str) -> date | None:
    m = _MONTH_RE.search(text)
    if not m:
        return None
    token = next(g for g in m.groups() if g)
    return _parse_date(token)


def _parse_date(value) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    for fmt in _DATE_PATTERNS:
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except (ValueError, AttributeError):
            continue
    return None


_CLINIC_RE = re.compile(r"at ([A-Z][\w&']+(?: [A-Z][\w&']+)*)")


def _find_provider(text: str) -> str | None:
    m = _CLINIC_RE.search(text)
    return m.group(1) if m else None
