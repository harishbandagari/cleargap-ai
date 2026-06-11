"""ClearGap AI — Application Configuration."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ── Paths ──────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
MEASURE_SPECS_DIR = DATA_DIR / "measure_specs"
DB_PATH = PROJECT_ROOT / "cleargap.db"
CHROMA_PERSIST_DIR = str(PROJECT_ROOT / "chroma_db")

# ── OpenAI (used from Step 4 onward) ───────────────────────────────────
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

# ── Measurement Period ─────────────────────────────────────────────────
# HEDIS evaluates services within a measurement year. We use the prior
# full calendar year as the measurement period.
MEASUREMENT_YEAR = 2025
MEASUREMENT_PERIOD_START = f"{MEASUREMENT_YEAR}-01-01"
MEASUREMENT_PERIOD_END = f"{MEASUREMENT_YEAR}-12-31"

# ── Synthetic Data Generation ──────────────────────────────────────────
N_MEMBERS = 150
RANDOM_SEED = 42  # reproducible datasets

# ── Governance (used from Step 5 onward) ───────────────────────────────
MIN_EXTRACTION_QUALITY = "Medium"  # minimum admissible AI evidence quality

# ── Dataset Version ────────────────────────────────────────────────────
CURRENT_DATASET_VERSION = "v1.0"
