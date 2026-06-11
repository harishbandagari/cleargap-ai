# Step 7 — Semantic Search + RAG ("Ask ClearGap")

**Component:** 4 · **Feature:** 5 · **Type:** AI · **Files:** `ai/rag.py`,
`ui/pages.py` (`render_ask`), `app.py`

## What this step does
A natural-language interface that answers questions grounded in (1) the HEDIS measure
specs and (2) per-member compliance summaries — so answers cite real sources instead of
hallucinating.

## Two routes (a lightweight query classifier)
This mirrors the NexusSupply hybrid router:

- **Structured route** — list/count questions like *"Which members have open diabetes
  gaps?"* are answered **deterministically** from the engine results (exact, auditable,
  zero hallucination), returning a member table.
- **Semantic route** — conceptual questions like *"What qualifies for diabetic eye exam
  compliance?"* use retrieval + an LLM answer grounded in the retrieved context.

## Retrieval (`KnowledgeBase`)
- **Corpus** = the 4 measure-spec docs + one compliance-summary doc per member (154 docs
  on the demo data).
- **Embeddings mode** (when `OPENAI_API_KEY` is set): each doc is embedded with
  `text-embedding-3-small`; queries are matched by cosine similarity. This is genuine
  semantic search — it matches meaning, not keywords.
- **Keyword mode** (offline fallback): transparent term-overlap scoring so the feature
  still works without a key, clearly labelled in the UI.

## Why RAG matters here
Grounding answers in the measure specs and the member data is what stops the assistant
from inventing HEDIS rules. Retrieved sources are shown with every answer, keeping the
"explainable / auditable" promise.

## Verified behaviour (offline)
```
corpus docs: 154 | retriever mode: keyword
"Which members have open diabetes gaps?" → Structured route → 7 members
"What qualifies for diabetic eye exam compliance?" → Semantic route → top source: EED spec
```

## Note
The knowledge base is cached per session and keyed on encounter count, so after the AI
evidence workflow closes gaps, the assistant's member summaries refresh automatically.
