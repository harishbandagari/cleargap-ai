# Step 1 — HEDIS Measure Engine (Deterministic)

**Component:** 1 of 5 · **Type:** Rules (no AI) · **Files:**
`engine/models.py`, `engine/measure_engine.py`, `ingestion/loader.py`

## What this step does
Given a member and their clinical data, decide compliance for each of the four
measures. This is the **auditable core** — pure rules, same input → same output.

Each member/measure gets one of four verdicts:

| Status | Meaning |
|--------|---------|
| `Not Eligible` | Member isn't in the measure's denominator |
| `Excluded` | Eligible by condition, but removed (hospice, mastectomy) |
| `Compliant` | Eligible and the required service was found |
| `Non-Compliant` | Eligible, not excluded, service missing → **OPEN CARE GAP** |

## Why no AI here
Compliance determination must be deterministic and auditable (NCQA audits HEDIS).
A regulator must be able to replay the exact same decision. AI is intentionally
kept out of this layer — it only feeds *evidence* in later (Steps 4–6).

## The three pieces

### 1. `ingestion/loader.py` — DataStore
Reads the raw files, validates every record through the Pydantic schemas, and
indexes them by member for fast lookup. It is **mutable**: Step 6 injects an
AI-recovered eye-exam encounter here, then the engine simply re-runs.

### 2. `engine/models.py` — result types
`MeasureResult` carries the verdict, a short `reason`, the `evidence` that
supported it, and the `evidence_source` (claim / lab / AI-extracted note).
`explanation` is left empty here and filled by the Explainability Assistant (Step 8).

### 3. `engine/measure_engine.py` — the rules
One function per measure. Each follows: denominator check → exclusion check →
numerator check. For example, EED (diabetic eye exam):

- Denominator: `has_diabetes` and age 18–75
- Exclusion: `in_hospice`
- Numerator: a retinal eye-exam encounter within the measurement year

The numerator looks at **encounters**, so when the AI later injects an encounter
recovered from a note, this same code closes the gap — no special-casing.

## How the evidence-source trick works (for EED)
The engine tags evidence as `Clinical Note (AI-extracted)` when the encounter's
`provider` field contains "note". Step 6 sets that tag on AI-recovered exams, so
the UI can visibly show which gaps were closed by AI vs. by structured claims.

## Result on the generated data
```
BCS: denom=33  compliant=24  gaps=9   rate=72.7%
CDC: denom=31  compliant=24  gaps=7   rate=77.4%
EED: denom=31  compliant=17  gaps=14  rate=54.8%   ← ~10 recoverable from notes
CBP: denom=45  compliant=25  gaps=20  rate=55.6%
Total open gaps: 50
```

## Try it
```python
from ingestion.loader import load_datastore
from engine.measure_engine import evaluate_population
results = evaluate_population(load_datastore())
open_gaps = [r for r in results if r.is_open_gap]
```
