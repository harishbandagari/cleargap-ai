# Step 6 — Clinical Evidence Review (Feature 4)

**Feature:** 4 · **Type:** AI + Rules orchestration + UI · **Files:**
`ai/pipeline.py`, `ui/pages.py` (`render_evidence_review`), `app.py`

## What this step does
Ties Steps 4 and 5 together into the end-to-end workflow and shows it visually — this
is where the whole "Rules decide, AI assists" thesis becomes a live demo.

## The orchestration (`ai/pipeline.py`)
For each diabetic member who still has an **open EED gap** and has clinical notes:

1. **Extract** — run the AI Evidence Extraction Agent on each note (Step 4).
2. **Validate** — run the Governance Validation Engine on the proposal (Step 5).
3. **Inject** — if admitted, add a structured `RetinalEyeExam` encounter to the
   DataStore (tagged as note-sourced) and stop processing that member.
4. The Measure Engine re-evaluates and the gap closes — using the *same* numerator
   code as for a normal claim. No special-casing.

It is **idempotent**: members already compliant are skipped, so re-running is safe.

## The UI (`render_evidence_review`)
- Shows whether extraction is running in LLM or heuristic mode.
- A button runs the workflow and records before/after EED gap counts.
- For every processed note it shows the full evidence trail:
  1. the original clinical note,
  2. the AI-extracted structured evidence (+ method + rationale),
  3. each deterministic governance check with ✅/❌ and the reason,
  4. the final verdict.

## Verified end-to-end result
```
EED open gaps BEFORE: 14
Closed by AI: 8     Blocked by governance: 0
EED open gaps AFTER: 6
```
Eight gaps were closed using eye exams that existed *only in free-text notes* — the
concrete proof that AI adds value a rules engine cannot, while governance keeps every
closure auditable.

## Note on state
The DataStore is cached for the session and mutated in place, so once the workflow
runs, the Dashboard, Worklist, and Drill-Down all reflect the AI-closed gaps.
