# ClearGap AI — Final Requirements (Locked MVP)

**Status:** Locked v1.0 · **Owner:** Harish Bandagari · **Updated:** 2026-06-11

## Product Vision

ClearGap AI is an AI-assisted Healthcare Quality Review System that helps healthcare
quality teams identify HEDIS care gaps, validate compliance using deterministic measure
logic, and leverage AI for evidence extraction, semantic search, and explainable decision
support.

### Core Principle

**Rules decide. AI assists.**

HEDIS compliance determination is always performed by deterministic measure logic.

AI is used only for:

- Extracting information from unstructured clinical notes
- Retrieving relevant measure specifications and evidence
- Generating human-readable explanations

AI never makes compliance decisions independently.

---

## Problem Statement

Healthcare quality teams must improve HEDIS performance by identifying members with open
care gaps and ensuring required preventive and chronic care services are completed.

Current workflows require:

- Manual report analysis
- Clinical chart review
- Measure interpretation
- Gap validation
- Member prioritization

These activities are time-consuming, difficult to scale, and challenging to audit.

---

## Target Users

- **Primary:** Healthcare Quality Analyst
- **Secondary:** Care Manager
- **Tertiary:** Quality Program Lead

---

## Supported Measures (MVP)

Simplified approximations of the following HEDIS measures (models denominator, numerator,
exclusion, and care-gap concepts without attempting full NCQA certification):

- **BCS** — Breast Cancer Screening
- **CDC** — Diabetes HbA1c Testing
- **EED** — Diabetic Eye Exam
- **CBP** — Controlling High Blood Pressure

---

## Data Sources

**Structured data:** Members, Demographics, Conditions, Claims-like records, Lab results,
Risk score (synthetic field only, not ML-generated).

**Unstructured data:** Clinical notes, Simplified measure specifications.

All datasets are synthetic. No PHI is used.

---

## System Components

### Component 1 — HEDIS Measure Engine (Deterministic)
Denominator, numerator, exclusion evaluation, and open care-gap identification.
Outputs: Compliant / Non-Compliant / Excluded. **No AI involvement.**

### Component 2 — Governance Validation Engine (Deterministic)
Validates AI-extracted evidence before it can influence compliance.
Checks: eligible member, valid service identified, measurement period satisfied, exclusion status.
**AI proposes evidence → Governance validates → Measure Engine decides.**

### Component 3 — Evidence Extraction Agent (AI)
Converts unstructured clinical notes into structured evidence.
- Input: "Patient completed retinal eye examination at VisionCare Clinic on March 12."
- Output: Service = Retinal Eye Exam, Date = March 12, Evidence Type = Clinical Note, Extraction Quality = High.
- Extracted evidence passes through Governance Validation before the Measure Engine uses it.

### Component 4 — Semantic Search + RAG Assistant (AI)
Answers questions grounded in measure specifications, member evidence, and compliance results.
Retrieved context is displayed alongside responses.

### Component 5 — Explainability Assistant (AI)
Translates compliance decisions into plain English to increase transparency and auditability.

---

## Product Features

- **Feature 1 — Population Dashboard:** Total members, open care gaps, compliance rates by measure, gap distribution.
- **Feature 2 — Prioritized Worklist:** Member / open gap / priority, ranked by open-gap count, age, synthetic risk score.
- **Feature 3 — Member Drill-Down:** Demographics, measure eligibility, exclusions, compliance status, supporting evidence, open gaps.
- **Feature 4 — Clinical Evidence Review:** Original note → AI-extracted evidence → governance validation status → final compliance outcome.
- **Feature 5 — Ask ClearGap:** Natural-language RAG interface over members, measures, evidence, and compliance decisions. Answers include sources.

---

## AI Concepts Demonstrated

- **RAG** — ground responses in measure specs and member evidence.
- **Semantic Search** — retrieve by meaning, not keywords.
- **Governance Validation** — separate AI-generated evidence from compliance decision-making.
- **Explainable AI** — every conclusion includes supporting evidence and rule-verification details.
- **Structured Information Extraction** — convert free-text clinical notes into machine-readable evidence.

---

## Out of Scope

Real PHI · EHR integrations · NCQA certification · CMS Star calculations · Predictive ML
models · Automated outreach · Clinical decision support · Large multi-agent ecosystems ·
Production-scale infrastructure.

---

## Success Criteria

A user can:

1. Load a synthetic population.
2. Calculate HEDIS compliance.
3. Identify open care gaps.
4. Extract evidence from clinical notes.
5. Validate evidence through governance rules.
6. Review explainable compliance decisions.
7. Ask natural-language questions grounded in source data.
8. Trace every decision back to supporting evidence and measure logic.

---

## Build Sequence (incremental — one feature at a time)

We build bottom-up so there's always something runnable, and we pause to learn the AI
concept introduced at each step.

| Step | What we build | New concept learned |
|------|---------------|---------------------|
| 0 | Project scaffold + synthetic data generator | Data modeling, Pydantic validation |
| 1 | Component 1: HEDIS Measure Engine (deterministic) | Rules engine, denominator/numerator/exclusion logic |
| 2 | Feature 1: Population Dashboard | Surfacing structured results in UI |
| 3 | Feature 2 + 3: Worklist + Member Drill-Down | Prioritization, transparency views |
| 4 | Component 3: Evidence Extraction Agent (AI) | Structured information extraction from free text |
| 5 | Component 2: Governance Validation Engine | Deterministic validation gate for AI output |
| 6 | Feature 4: Clinical Evidence Review | End-to-end AI→governance→rules workflow |
| 7 | Component 4 + Feature 5: Semantic Search + RAG ("Ask ClearGap") | Embeddings, vector search, RAG |
| 8 | Component 5: Explainability Assistant | Grounded natural-language generation |

---

## Resume Positioning

Built ClearGap AI, an AI-assisted Healthcare Quality Review System leveraging HEDIS measure
logic, semantic search, RAG, governance validation, structured information extraction, and
explainable AI to identify and validate care gaps from structured and unstructured
healthcare data.

---

## Glossary

**HEDIS** quality-measure framework · **VBC** value-based care · **Care gap** needed-but-not-received
service · **Denominator** eligible population · **Numerator** members who met the measure ·
**Exclusion** members removed for clinical/eligibility reasons · **NCQA** governs/audits HEDIS.
