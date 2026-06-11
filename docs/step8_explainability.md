# Step 8 — Explainability Assistant (AI)

**Component:** 5 · **Type:** AI · **Files:** `ai/explainer.py`,
`ui/pages.py` (Member Drill-Down "Explain" button)

## What this step does
Translates a deterministic compliance decision into 1–2 plain-English sentences a
non-technical care manager can act on — e.g.:

> "Mary Smith qualifies for Breast Cancer Screening and is not excluded, but no
> mammogram was found in the 2-year window. Therefore the care gap remains open."

## Grounded, not generative-from-scratch
The explainer is given only the **structured facts** the engine already produced
(status, reason, evidence, conditions). The model's job is phrasing, not deciding —
it is explicitly instructed not to invent clinical detail or give medical advice. This
keeps explanations faithful to the auditable decision.

## Two modes
- **LLM mode** (`OPENAI_API_KEY` set): `gpt-4.1-mini`, low temperature, facts-only prompt.
- **Template mode** (offline): a deterministic sentence template per status. Because it's
  rule-based, it's perfectly reproducible — arguably ideal for an audit context.

## Where it shows up
On the **Member Drill-Down** page, a single button generates a plain-English line under
each measure card, completing the transparency story: number → rule → evidence →
explanation.

## Why it matters
Explainability drives adoption. Quality, care-management, and audit staff won't trust a
black box. Pairing deterministic decisions with grounded natural-language explanations
gives both rigor (the rules) and accessibility (the words).
