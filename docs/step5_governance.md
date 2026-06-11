# Step 5 — Governance Validation Engine (Deterministic)

**Component:** 2 · **Type:** Rules (no AI) · **File:** `governance/validator.py`

## What this step does
Decides whether a piece of **AI-proposed evidence** is admissible before the measure
engine is allowed to use it. This is the guardrail that keeps AI out of the actual
compliance decision.

> AI proposes evidence → **Governance validates** → Measure Engine decides.

## The six deterministic checks
Each is binary and logged with a human-readable detail:

| Check | Passes when |
|-------|-------------|
| Service Detected | The note actually reported an eye exam |
| Extraction Quality | Quality ≥ minimum (`config.MIN_EXTRACTION_QUALITY`, default Medium) |
| Valid Service | Service type is `RetinalEyeExam` (correct for EED) |
| Measurement Period | Service date falls inside the measurement year |
| Eligible Member | Member is in the EED denominator (diabetic, 18–75) |
| Exclusion Status | Member is not excluded (e.g., hospice) |

Evidence is **admitted only if all checks pass**. Any failure blocks it, and the
`GovernanceResult.summary` states exactly which checks failed.

## Why this is the most important design choice
This is the "let AI propose, let deterministic code dispose" principle. The AI can be
creative about reading messy prose, but it can never *decide* compliance or sneak in
an out-of-period or ineligible result. Legal/compliance/audit teams can trust the
output because the binding logic is pure, replayable code — not a model's judgment.

## Output: `GovernanceResult`
`admitted` (bool) + the full list of `GovernanceCheck`s, so the UI can show the entire
pass/fail trail (Feature 4, Step 6).
