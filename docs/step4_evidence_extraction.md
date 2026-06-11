# Step 4 — Evidence Extraction Agent (AI)

**Component:** 3 · **Type:** AI · **File:** `ai/evidence_extractor.py`

## What this step does
Reads an unstructured clinical note and extracts structured evidence about whether a
**retinal/dilated eye exam** (EED measure) happened — including the date, provider, and
an `extraction_quality` rating. This is the genuine AI-only capability: a rules engine
cannot read prose.

## Why this is the project's centerpiece
Some diabetic eye exams exist **only** in clinical notes, never in structured claims
(by design in our generator). Structured data alone marks those members as having an
open gap. The AI recovers the service from text so the gap can be correctly closed —
demonstrating value rules cannot provide.

## Output: `ExtractedEvidence`
```
service_detected, service_type, service_date, provider,
extraction_quality (High/Medium/Low/None), method (llm/heuristic), rationale
```
Crucially, this output is **a proposal, not a decision**. It must pass Governance
(Step 5) before the measure engine will use it.

## Two modes
- **LLM mode (default when `OPENAI_API_KEY` is set):** `gpt-4.1-mini` with a strict
  system prompt and JSON response format. Temperature 0 for stability. It is told to
  report *only* a genuine retinal/dilated exam and not infer one from unrelated visits.
- **Heuristic mode (offline fallback):** keyword + date-regex extraction, clearly
  labelled `method="heuristic"`, so the pipeline demos without a key and we never
  misrepresent where the evidence came from.

## Verified behaviour (heuristic mode, on the synthetic notes)
```
notes=25  detected_eye_exam=10  rejected=15
```
The 10 detections are the note-only eye exams; the 15 rejections are distractor
visit notes (true negatives). With an API key, the LLM does the same extraction with
better handling of unusual phrasing.

## Design note
The agent only *proposes* evidence and always reports its `method` and `rationale`.
This keeps the audit trail honest and sets up the governance gate in Step 5.
