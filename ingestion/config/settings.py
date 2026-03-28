"""
ingestion/config/settings.py
────────────────────────────
Central configuration for the scraper layer.
Everything downstream (warehouse loader, dbt, Airflow DAG) reads from here or from .env.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# ── Paths ────────────────────────────────────────────────────────────────────
ROOT_DIR      = Path(__file__).resolve().parents[2]          # project root
INGESTION_DIR = ROOT_DIR / "ingestion"
DATA_LAKE_DIR = ROOT_DIR / "data_lake" / "raw"
LOG_DIR       = INGESTION_DIR / "logs"

DATA_LAKE_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# ── Env ──────────────────────────────────────────────────────────────────────
load_dotenv(ROOT_DIR / "configs" / ".env")

# ── Scraper ──────────────────────────────────────────────────────────────────
BASE_URL           = "https://internshala.com"
START_PAGE         = int(os.getenv("SCRAPER_START_PAGE", 1))
REQUEST_TIMEOUT    = (5, 30)           # (connect, read)
MIN_DELAY          = float(os.getenv("SCRAPER_MIN_DELAY", 1.0))
MAX_DELAY          = float(os.getenv("SCRAPER_MAX_DELAY", 3.0))
SAVE_RAW_HTML      = os.getenv("SAVE_RAW_HTML", "true").lower() == "true"

# ── AWS / S3 (optional; ignored when running locally) ────────────────────────
USE_S3             = os.getenv("USE_S3", "false").lower() == "true"
AWS_BUCKET         = os.getenv("AWS_BUCKET", "internships-data")
AWS_REGION         = os.getenv("AWS_REGION", "ap-south-1")

# ── Postgres (warehouse) ─────────────────────────────────────────────────────
PG_HOST            = os.getenv("PG_HOST", "localhost")
PG_PORT            = int(os.getenv("PG_PORT", 5432))
PG_DB              = os.getenv("PG_DB", "internships")
PG_USER            = os.getenv("PG_USER", "postgres")
PG_PASSWORD        = os.getenv("PG_PASSWORD", "postgres")

# ── CSV fields (order matters for warehouse loader) ───────────────────────────
FIELDS = [
    "name", "company_name", "location", "start_date", "apply_by",
    "stipend", "applicants", "duration", "number_of_openings",
    "website_link", "about_the_internship", "skills_required",
    "who_can_apply", "activity_on_internshala",
    "detail_url",          # ← extra: used for deduplication in DB
    "scraped_at",          # ← extra: timestamp for incremental loads
]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",
]