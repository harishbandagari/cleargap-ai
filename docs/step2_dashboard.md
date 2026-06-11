# Step 2 — Population Quality Dashboard

**Feature:** 1 · **Type:** UI over deterministic results · **Files:**
`engine/analytics.py`, `ui/pages.py` (`render_dashboard`), `app.py`

## What this step does
Gives quality teams a population-level view: total members, total open care gaps,
members with gaps, compliance rate by measure, and the open-gap distribution.

## How it works
1. `app.py` loads the validated `DataStore` once (`@st.cache_resource`) and runs the
   measure engine each render (cheap for ~150 members).
2. `analytics.population_summary()` rolls the flat `MeasureResult` list into:
   - top-line counts,
   - per-measure denominator / compliant / open-gap / excluded / rate,
   - a gap-distribution map.
3. `render_dashboard()` shows metrics, a compliance-rate bar chart, a measure-detail
   table, and a gap-distribution chart — all native Streamlit (no extra deps).

## Key idea
The dashboard contains **no business logic** — it only visualizes what the
deterministic engine already decided. Compliance math lives in one place (Step 1),
so the UI can never disagree with the engine.

## Run it
```bash
streamlit run app.py
```
Then open the "Population Dashboard" page.
