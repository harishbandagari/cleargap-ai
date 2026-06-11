# How I Built an AI System That Closes Healthcare Quality Gaps — Without Letting AI Make a Single Compliance Decision

## This project demonstrates deterministic rules engines, structured information extraction, a governance gate, RAG, semantic search, and explainable AI — applied to a problem every US health plan deals with: HEDIS care gaps.

---

Everyone is building healthcare AI that "reads charts" and spits out conclusions. Most of it is impossible to audit — and in healthcare quality, an answer you can't audit is an answer you can't use.

I wanted to build the opposite: an AI system where the *compliance decisions* are 100% deterministic and replayable, and AI is used only for the things rules genuinely can't do — like reading a doctor's free-text note. 

The result is **ClearGap AI**, an AI-assisted Healthcare Quality Review System. It takes a population of health-plan members, figures out who has an open **HEDIS care gap** (an overdue screening or test), and — crucially — uses AI to recover services that were documented only in unstructured clinical notes and never made it into the structured claims data. Every gap closure passes through a deterministic governance gate and carries a full evidence trail.

The guiding principle of the whole system is one sentence:

> **Rules decide. AI assists.**

Along the way, this project touches five concepts every product manager will encounter when building or evaluating AI products:

1. **Deterministic Rules Engines** — and knowing when *not* to use AI
2. **Structured Information Extraction** — using AI to turn messy text into machine-readable facts
3. **Governance Engines** — letting AI propose, but never decide
4. **RAG + Semantic Search** — grounding answers so the AI doesn't make things up
5. **Explainable AI** — making every decision auditable and human-readable

If any of those terms are new, don't worry — I explain each as we go.

---

## The Real-World Problem This Solves

US healthcare is shifting from fee-for-service to **Value-Based Care (VBC)** — health plans and providers are increasingly paid based on *quality outcomes*, not volume. The dominant way quality gets measured is **HEDIS** (Healthcare Effectiveness Data and Information Set): a standardized set of measures like "did diabetic members get an HbA1c test this year?" and "did eligible women get a mammogram?"

When a member is *eligible* for a measure but the required service is *missing*, that's an **open care gap**. Closing gaps is how plans improve HEDIS scores, CMS Star Ratings, and VBC reimbursement.

Today, finding and closing gaps is painfully manual:

- **Analysts** pull reports and cross-reference measure specifications.
- **Care managers** chase down members for overdue screenings.
- And the hardest part: **chart review** — humans reading clinical notes by hand to confirm a service actually happened, because the structured claims data didn't capture it.

That last part is the expensive bottleneck. A diabetic member may have *had* their eye exam — it's right there in a clinical note — but if it never hit a claim, the structured data shows an open gap and the member gets chased unnecessarily (or worse, the plan loses credit for care that was actually delivered).

That's exactly the gap ClearGap AI is built to close.

---

## Concept 1: Deterministic Rules Engines — Knowing When *Not* to Use AI

Here's the most important product decision in the entire project: **HEDIS compliance is not an AI problem.**

A measure like "diabetic eye exam" has a precise definition: who's in the denominator (diabetics aged 18–75), who's excluded (hospice), and what counts as compliant (a retinal/dilated exam in the measurement year). These are binary, rule-based facts. A regulator auditing your HEDIS results must be able to replay the exact same decision and get the exact same answer.

If you ask a large language model "is this member compliant?", you get an answer that is plausible, fluent, and *unauditable*. That's a non-starter.

So the heart of ClearGap is a plain, deterministic Python engine. One function per measure, each following the same shape: **denominator → exclusions → numerator.**

```python
def evaluate_eed(member, store):
    """Diabetic eye exam: diabetics 18–75, retinal/dilated exam in the year."""
    age = age_as_of(member.date_of_birth)
    eligible = member.has_diabetes and 18 <= age <= 75
    if not eligible:
        return MeasureResult(..., status=ComplianceStatus.NOT_ELIGIBLE)
    if member.in_hospice:
        return _excluded(member, MeasureCode.EED, "Member in hospice.")

    exams = [e for e in store.encounters_for(member.member_id)
             if e.service_type == ServiceType.RETINAL_EYE_EXAM
             and _in_measurement_year(e.service_date)]
    if exams:
        return _compliant(member, MeasureCode.EED, ...)
    return _open_gap(member, MeasureCode.EED,
                     "No documented eye exam during the measurement year.")
```

Same input, same output, every time. On my synthetic population of 150 members, this engine produces:

```
BCS: denom=33  compliant=24  gaps=9   rate=72.7%
CDC: denom=31  compliant=24  gaps=7   rate=77.4%
EED: denom=31  compliant=17  gaps=14  rate=54.8%
CBP: denom=45  compliant=25  gaps=20  rate=55.6%
Total open gaps: 50
```

**Why this matters for PMs:** The instinct to put AI everywhere is a trap. Mature AI product thinking is about drawing a hard line between *fuzzy reasoning* (great for AI) and *binding decisions* (must be deterministic). If a competitor's "AI compliance engine" uses an LLM to decide compliance, that's a red flag, not a feature. Knowing when *not* to use AI is itself a senior skill.

---

## Concept 2: Structured Information Extraction — The One Thing Only AI Can Do

So if rules do the deciding, where does AI earn its place? Right here.

Remember the bottleneck: some services are documented **only** in unstructured clinical notes, never in structured claims. A rules engine reading the claims table will mark these members as having an open gap — because, as far as structured data is concerned, the service never happened.

A note like this is invisible to the rules engine:

> *"Patient seen at Downtown Vision Center on March 07, 2025 for annual diabetic eye screening. Fundus exam performed; retina appears healthy."*

A human chart reviewer would instantly recognize this as a completed retinal eye exam. That's the task I handed to AI: **read the prose, extract structured facts.** This is called *structured information extraction*, and it's exactly what LLMs are uniquely good at — and exactly what rules cannot do.

The **Evidence Extraction Agent** reads a note and returns a structured object:

```python
class ExtractedEvidence(BaseModel):
    member_id: str
    note_id: str
    service_detected: bool
    service_type: str | None          # e.g., "RetinalEyeExam"
    service_date: date | None
    provider: str | None
    extraction_quality: str           # High / Medium / Low / None
    method: str                       # "llm" or "heuristic"
    rationale: str
```

The agent is given a strict instruction: report *only* a genuine retinal/dilated eye exam, and never infer one from an unrelated visit. To prove it discriminates rather than pattern-matches, my synthetic data includes 15 "distractor" notes (routine visits with no eye exam). On the 25 total notes:

```
detected_eye_exam = 10     rejected = 15
```

Ten real eye-exam notes recovered, fifteen distractors correctly ignored.

One design subtlety worth calling out: **the extracted evidence is a *proposal*, not a decision.** The agent never closes a gap. It hands its proposal to the governance engine (next concept). It also always reports *how* it extracted (LLM vs. offline heuristic) and a one-line rationale, so the audit trail stays honest.

**Why this matters for PMs:** The highest-value AI features sit exactly where the old workflow has an expensive human-in-the-loop bottleneck — here, manual chart review. When you're hunting for an AI use case, don't ask "where could we add AI?" Ask "where are humans currently reading unstructured information to produce a structured answer?" That's the gold.

---

## Concept 3: Governance Engines — Let AI Propose, Let Rules Dispose

This is the concept I think PMs should study most closely, because it's what makes the whole system trustworthy.

The AI has now *proposed* that a member had an eye exam. Should we believe it? Not blindly. There are deterministic questions that must be answered before that evidence can influence a compliance decision:

- Did the AI actually detect a service, or is it guessing?
- Is the extraction quality high enough to act on?
- Is the detected service the *right* service for this measure?
- Did it happen inside the measurement period?
- Is the member even eligible for this measure?
- Is the member excluded?

These are binary, rule-based checks. So a **Governance Validation Engine** — completely separate from the AI — runs them. Only if *all* pass is the evidence admitted.

```python
def validate_evidence(evidence, member):
    checks = [
        _check_service_detected(evidence),
        _check_extraction_quality(evidence),
        _check_valid_service(evidence),
        _check_measurement_period(evidence),
        _check_eligible_member(member),
        _check_not_excluded(member),
    ]
    admitted = all(c.passed for c in checks)
    return GovernanceResult(admitted=admitted, checks=checks, ...)
```

The flow, in one line:

> **AI proposes evidence → Governance validates → Measure Engine decides.**

The AI is *never* asked "is this member compliant?" It's only asked "what does this note say?" The binding logic lives in deterministic code that a compliance officer can read, test, and replay. And blocked evidence isn't silently dropped — every check's pass/fail and reason is recorded and shown to the user.

**Why this matters for PMs:** Every AI product that makes recommendations (clinical, financial, hiring, anything) needs this separation. Let the AI be creative; enforce the rules with code, not prompts. This is the architecture that legal, compliance, and clinical-governance teams will actually approve — and "approvable" is the difference between a demo and a deployed product.

---

## Concept 4: RAG + Semantic Search — Grounding the "Ask ClearGap" Assistant

Quality teams also want to *ask questions* — "What qualifies for diabetic eye exam compliance?" or "Which members have open diabetes gaps?" If you point a raw LLM at these, it'll happily invent HEDIS rules that sound right and aren't.

The fix is **RAG (Retrieval-Augmented Generation):** before the AI answers, retrieve the relevant source documents from *your* data and force the answer to be grounded in them. ClearGap's knowledge base has two kinds of documents:

1. The four simplified HEDIS **measure specifications**.
2. One **compliance summary per member**, generated from the engine results.

That's 154 documents on the demo data.

**Semantic search** is how the right documents get retrieved. Instead of keyword matching, every document is converted into a *vector* (a list of numbers capturing its meaning) using OpenAI embeddings. A question is embedded the same way, and we find the documents whose vectors are closest — so "what counts toward the eye exam measure?" retrieves the EED spec even if it doesn't share the exact words.

But here's a nuance I borrowed from a prior project: **not every question should be answered by the LLM.** A question like *"Which members have open diabetes gaps?"* is a precise, structured query — the kind where an LLM might miscount. So ClearGap uses a lightweight **query router**:

- **Structured route:** list/count questions are answered *deterministically* from the engine results — exact, no hallucination — and returned as a member table.
- **Semantic route:** conceptual questions use retrieval + a grounded LLM answer, with the source documents shown.

On the demo data: *"Which members have open diabetes gaps?"* → Structured route → returns exactly 7 members. *"What qualifies for diabetic eye exam compliance?"* → Semantic route → top source is the EED spec.

**Why this matters for PMs:** RAG is non-negotiable for any AI that answers questions about your company's data — without it, you're trusting the model's training data, which knows nothing about your members or your measure definitions. And routing matters: the smartest move is often to *not* use the LLM when a deterministic query is more reliable.

---

## Concept 5: Explainable AI — "Why Is This Member Non-Compliant?"

A status of "Non-Compliant" is useless to a care manager who can't see *why*. So the final piece is an **Explainability Assistant** that turns a deterministic decision into one or two plain-English sentences:

> *"Mary Smith qualifies for Breast Cancer Screening and is not excluded, but no mammogram was found in the 2-year window. Therefore the care gap remains open."*

The critical design detail: the explainer is fed *only the structured facts the engine already produced* (status, reason, evidence, conditions). Its job is phrasing, not deciding — it's explicitly instructed never to invent clinical detail or give medical advice. So the explanation can never disagree with the auditable decision.

It runs in two modes: an LLM (`gpt-4.1-mini`) when an API key is set, and a deterministic sentence template offline — which, being rule-based, is perfectly reproducible (arguably ideal for an audit).

**Why this matters for PMs:** Explainability drives adoption. Enterprise and clinical teams won't trust a black box, no matter how accurate. Pairing rigorous decisions (the rules) with accessible explanations (the words) is what converts skeptics into users.

---

## How It All Connects: A Full Walkthrough

Let's trace one member through the whole system.

**The setup:** Member MBR-0031 is a 73-year-old diabetic. The structured claims data has no eye-exam encounter for 2025. (She also has an unrelated allergy-visit note on file — a distractor the AI must not be fooled by.)

**Step 1 — Measure Engine (rules).** The engine checks: diabetic, age in range, not in hospice → eligible. No eye-exam encounter in the measurement year → **EED status: Non-Compliant (open gap).**

**Step 2 — Evidence Extraction (AI).** ClearGap finds a clinical note for this member and reads it: *"...annual diabetic eye screening. Fundus exam performed..."* The agent extracts: `service_detected=true, service_type=RetinalEyeExam, date=2025-03-07, quality=High`.

**Step 3 — Governance (rules).** The proposal runs the gauntlet:

```
✅ Service Detected      — an eye exam was reported
✅ Extraction Quality    — 'High' ≥ minimum 'Medium'
✅ Valid Service         — 'RetinalEyeExam' is valid for EED
✅ Measurement Period    — 2025-03-07 is within the measurement year
✅ Eligible Member       — in the EED denominator
✅ Exclusion Status      — not in hospice
→ Admitted.
```

**Step 4 — Inject + re-decide (rules).** Because the evidence was admitted, a structured encounter (tagged as note-sourced) is injected into the data store, and the *same* measure engine re-runs. The numerator is now satisfied → **EED status: Compliant.** The gap is closed — and the member card shows a 🤖 marker indicating the evidence came from an AI-read note.

**The population-level result:** running this workflow across everyone takes EED open gaps from **14 down to 6 — 8 gaps closed purely from evidence buried in free text**, every one of them governance-validated and fully traceable.

That's the entire thesis of the project, made measurable: AI did something rules never could (read the notes), and rules kept AI honest (validated and decided).

---

## The Data: Why Synthetic, and How It's Designed

ClearGap runs on a 100% synthetic, **non-PHI** population — 150 members with demographics, conditions, labs, claims-like encounters, and clinical notes. Everything is generated by a seeded script, so the dataset is realistic *and* reproducible.

The most important design choice is in the diabetic eye-exam data. Diabetics are split into three buckets:

```python
bucket = random.choices(
    ["structured", "note_only", "none"], weights=[0.40, 0.30, 0.30]
)[0]
```

- **structured** → the exam is a normal claim (rules find it).
- **note_only** → the exam exists *only* in a clinical note (rules miss it — this is the AI's moment).
- **none** → it genuinely never happened (a real gap that *should* stay open).

Plus 15 distractor notes with no eye exam, so the AI has to discriminate. This deliberate structure is what lets the project *demonstrate*, with numbers, that AI closes gaps structured data alone cannot — without ever closing a gap that shouldn't be closed.

Every record is also validated through a Pydantic schema at generation time. A bad `member_id` or an out-of-range value is rejected at the gate, never silently loaded.

---

## The Tech Stack (And What Each Piece Does)

| Layer | Technology | What It Does (In Plain English) |
|---|---|---|
| **Rules Engine** | Plain Python | Deterministic HEDIS compliance — the auditable core |
| **Validation** | Pydantic | Checks every record at the gate; rejects bad data |
| **LLM** | OpenAI `gpt-4.1-mini` | Reads clinical notes, answers questions, writes explanations |
| **Embeddings** | `text-embedding-3-small` | Converts text to vectors for semantic search |
| **Semantic Search** | NumPy cosine similarity | Lightweight, transparent vector retrieval (no heavy DB) |
| **Data** | pandas | Loads and aggregates the synthetic population |
| **Frontend** | Streamlit | 5-page dashboard: population, worklist, drill-down, evidence review, ask |

A deliberate choice: every AI feature has a **transparent offline fallback** (keyword retrieval, heuristic extraction, template explanations), clearly labelled in the UI. The whole app runs and demos without an API key — and never pretends an offline result came from the LLM.

---

## What I Learned Building This (The Hard Parts)

### 1. The hardest design work was deciding what *not* to give the AI
The easy version hands the whole problem to a model. The valuable version draws a hard boundary: AI reads, rules decide. Designing the governance checks — *which* checks, what the quality threshold should be, how to show a blocked piece of evidence transparently — took far longer than wiring up the LLM call.

### 2. The data design *is* the demo
A pipeline that closes gaps is only impressive if some gaps genuinely require AI to close. Engineering the "note-only" bucket and the distractor notes — true positives the rules miss, and true negatives the AI must ignore — is what turns "I built an AI thing" into "AI closed 8 gaps structured data couldn't, and correctly ignored 15 irrelevant notes."

### 3. Reproducibility and auditability are features, not chores
Seeding the data, keeping the rules deterministic, having an offline mode that's clearly labelled, recording every governance check — none of this is glamorous, but it's exactly what makes the system *trustworthy* in a healthcare context. In this domain, "I can replay this decision" is a feature.

### 4. Routing beats a bigger prompt
For the Q&A assistant, the temptation is to throw everything at the LLM. But answering "which members have open gaps" deterministically — and reserving the LLM for genuinely fuzzy questions — is both more accurate and cheaper. Knowing which questions *not* to send to the model is its own kind of engineering.

---

## Running It Yourself

```bash
# Setup
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your OpenAI key to enable full LLM features

# Generate the synthetic population
python data/generator.py

# Launch
streamlit run app.py
```

Suggested demo flow: **Population Dashboard** → **Prioritized Worklist** → **Clinical Evidence Review** (click *Run AI Evidence Workflow* and watch EED gaps drop 14 → 6) → **Member Drill-Down** (click *Explain in plain English*) → **Ask ClearGap**.

Each build step also has its own explanation doc under `docs/`.

---

## Key Takeaways for Product Managers

If you're building or evaluating AI products in a regulated or high-stakes domain, here are the principles this project is built on:

1. **Draw a hard line between fuzzy reasoning and binding decisions.** AI for the former, deterministic code for the latter. In ClearGap, AI reads notes; rules decide compliance.

2. **Find the AI use case where humans read unstructured data for a living.** That manual chart review is the bottleneck worth automating — and the one place rules genuinely can't compete.

3. **Let AI propose, let rules dispose.** A governance gate between AI output and the decision is what makes the system auditable and approvable.

4. **Ground every answer (RAG), and route around the LLM when you can.** Retrieval stops hallucination; deterministic routing for structured questions beats trusting the model to count.

5. **Explainability and reproducibility are adoption features.** A correct answer nobody can audit won't get used. Show the evidence, show the checks, show the reasoning.

---

*Built by Harish Bandagari. Connect on [LinkedIn](https://linkedin.com/in/harishbandagari).*

*If you're a PM learning AI, the fastest way to understand these concepts is to apply them to a real problem — and then be just as deliberate about where you* keep *the AI out as where you put it in.*
