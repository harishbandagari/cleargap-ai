# Step 3 — Prioritized Worklist + Member Drill-Down

**Features:** 2 & 3 · **Type:** UI over deterministic results · **Files:**
`engine/analytics.py` (`build_worklist`, `member_detail`), `ui/pages.py`, `app.py`

## Feature 2 — Prioritized Worklist
A care manager can't chase 50 gaps at once. The worklist puts one row per member
with at least one open gap, ranked by a **deterministic** priority score:

```
score = open_gap_count * 10  +  risk_score * 5  +  (age / 85) * 2
```

Scores map to High / Medium / Low labels. Sorting and bucketing are pure rules —
nothing here is AI, so the ranking is reproducible and explainable.

## Feature 3 — Member Drill-Down
Full transparency for a single member:
- demographics, conditions/flags, risk, open-gap count;
- each measure's status with its reason and supporting evidence;
- an expander with the raw labs, encounters, and clinical notes on file.

When evidence came from an AI-extracted note (after Step 6), the card shows a 🤖
marker and labels the source — so a reviewer always knows AI vs. claims.

## Why this matters
These two views are how the product earns trust: every number on the dashboard can
be drilled into, down to the exact lab/encounter/note and the rule that used it.
This is the "Explainable AI / auditability" requirement made tangible — and it's all
still deterministic at this stage.

## Run it
`streamlit run app.py` → "Prioritized Worklist" and "Member Drill-Down" pages.
