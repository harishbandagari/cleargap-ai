# ClearGap AI

An AI-assisted Healthcare Quality Review System for identifying and validating **HEDIS
care gaps**. It combines a deterministic measure engine with AI for evidence extraction,
semantic search, and explainable decision support.

**Core principle: Rules decide. AI assists.** Compliance is always determined by
deterministic measure logic; AI is used only for reading unstructured notes, retrieving
context, and generating explanations.

See [`REQUIREMENTS.md`](REQUIREMENTS.md) for the full locked scope and build sequence.

## Status — complete (MVP)

Built incrementally, one feature at a time. Each step has an explanation doc in
[`docs/`](docs/):

- [x] **Step 0** — Project scaffold + synthetic data generator
- [x] [Step 1 — HEDIS Measure Engine (deterministic)](docs/step1_measure_engine.md)
- [x] [Step 2 — Population Dashboard](docs/step2_dashboard.md)
- [x] [Step 3 — Prioritized Worklist + Member Drill-Down](docs/step3_worklist_drilldown.md)
- [x] [Step 4 — Evidence Extraction Agent (AI)](docs/step4_evidence_extraction.md)
- [x] [Step 5 — Governance Validation Engine](docs/step5_governance.md)
- [x] [Step 6 — Clinical Evidence Review](docs/step6_clinical_evidence_review.md)
- [x] [Step 7 — Semantic Search + RAG ("Ask ClearGap")](docs/step7_rag_ask.md)
- [x] [Step 8 — Explainability Assistant](docs/step8_explainability.md)

## Architecture

```
                 ┌──────────────────────────────────────────────┐
   Synthetic     │  DataStore (validated via Pydantic schemas)   │
   data  ───────▶│  members · labs · encounters · clinical notes │
                 └───────────────┬──────────────────────────────┘
                                 │
        ┌────────────────────────┼─────────────────────────────┐
        ▼                        ▼                              ▼
 ┌────────────┐        ┌───────────────────┐          ┌──────────────────┐
 │  MEASURE   │        │  AI: Evidence      │          │  AI: RAG / Ask    │
 │  ENGINE    │        │  Extraction Agent  │          │  ClearGap         │
 │ (rules)    │        │  (reads notes)     │          │  (specs + members)│
 └─────┬──────┘        └─────────┬──────────┘          └──────────────────┘
       │                         │ proposes evidence
       │                         ▼
       │               ┌───────────────────┐
       │               │  GOVERNANCE        │  validates (deterministic)
       │               │  VALIDATION ENGINE │
       │               └─────────┬──────────┘
       │                         │ admitted → inject encounter
       ▼                         ▼
 ┌──────────────────────────────────────────────┐    ┌──────────────────┐
 │  Streamlit UI: Dashboard · Worklist ·          │    │ AI: Explainability│
 │  Member Drill-Down · Evidence Review · Ask     │◀───│ (plain English)   │
 └──────────────────────────────────────────────┘    └──────────────────┘
```

**Rules decide. AI assists.** The measure engine and governance engine are 100%
deterministic; AI only reads notes, retrieves context, and explains.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your OpenAI key (needed from Step 4)
```

## Generate the synthetic dataset

```bash
python data/generator.py
```

This writes synthetic (non-PHI) data to `data/raw/`:
- `members.csv` — demographics, conditions, exclusions, synthetic risk score
- `labs.csv` — HbA1c results
- `encounters.csv` — mammograms, eye exams, BP readings
- `clinical_notes.json` — free-text notes (some contain eye exams *not* in the claims)

## Run the app

```bash
streamlit run app.py
```

### Suggested demo flow
1. **Population Dashboard** — see compliance rates and ~50 open gaps.
2. **Prioritized Worklist** — the ranked care-manager worklist.
3. **Clinical Evidence Review** — click *Run AI Evidence Workflow*; watch EED gaps drop
   from 14 → 6 as the AI recovers eye exams from notes (each governance-validated).
4. **Member Drill-Down** — open a member; click *Explain in plain English*.
5. **Ask ClearGap** — try "Which members have open diabetes gaps?" (structured) and
   "What qualifies for diabetic eye exam compliance?" (semantic).

> The AI features (Steps 4, 7, 8) use OpenAI when `OPENAI_API_KEY` is set, and fall back
> to transparent offline modes (clearly labelled) so the whole app runs without a key.

## Supported measures (MVP)

BCS (breast cancer screening) · CDC (diabetes HbA1c) · EED (diabetic eye exam) · CBP
(controlling blood pressure). Simplified approximations — see `data/measure_specs/`.

## Project layout

```
app.py                 Streamlit app (5 pages)
config.py              Paths, model, measurement-year settings
validation/schemas.py  Pydantic data models (validation gate)
ingestion/loader.py    In-memory DataStore
engine/                Deterministic HEDIS measure engine + analytics
governance/            Deterministic AI-evidence validation gate
ai/                    Evidence extraction · RAG · explainability (the AI layer)
ui/pages.py            Page renderers
data/                  Synthetic data generator, measure specs, generated data
docs/                  Per-step build explanations (step1–step8)
Tutorial.md            Long-form walkthrough of the concepts
```

## Disclaimer

This is an educational portfolio project. It uses **only synthetic, non-PHI data** and
implements **simplified approximations** of HEDIS measures. It is **not** a certified
HEDIS engine and is **not** intended for clinical or production use.

## License

[MIT](LICENSE) © 2026 Harish Bandagari
