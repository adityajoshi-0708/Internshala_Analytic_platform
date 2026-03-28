"""
warehouse/db_loader.py
───────────────────────
Reads all JSON files from data_lake/raw/** and upserts them into Postgres.

Designed to be idempotent:
  • Uses ON CONFLICT (detail_url) DO UPDATE  → safe to re-run.
  • Processes files in chronological order; newer runs overwrite older data.

Called by:
  • python warehouse/db_loader.py             (CLI)
  • orchestration/dags/pipeline_dag.py        (Airflow, after scraper)
"""

import json
import logging
import psycopg2
import psycopg2.extras
from pathlib import Path
from datetime import datetime, timezone

from ingestion.config.settings import (
    DATA_LAKE_DIR, PG_HOST, PG_PORT, PG_DB, PG_USER, PG_PASSWORD
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# ── SQL ───────────────────────────────────────────────────────────────────────

UPSERT_SQL = """
INSERT INTO raw.internships (
    name, company_name, location, start_date, apply_by,
    stipend, applicants, duration, number_of_openings,
    website_link, about_the_internship, skills_required,
    who_can_apply, activity_on_internshala,
    detail_url, scraped_at, loaded_at
) VALUES (
    %(name)s, %(company_name)s, %(location)s, %(start_date)s, %(apply_by)s,
    %(stipend)s, %(applicants)s, %(duration)s, %(number_of_openings)s,
    %(website_link)s, %(about_the_internship)s, %(skills_required)s,
    %(who_can_apply)s, %(activity_on_internshala)s,
    %(detail_url)s, %(scraped_at)s, %(loaded_at)s
)
ON CONFLICT (detail_url) DO UPDATE SET
    name                    = EXCLUDED.name,
    company_name            = EXCLUDED.company_name,
    location                = EXCLUDED.location,
    start_date              = EXCLUDED.start_date,
    apply_by                = EXCLUDED.apply_by,
    stipend                 = EXCLUDED.stipend,
    applicants              = EXCLUDED.applicants,
    duration                = EXCLUDED.duration,
    number_of_openings      = EXCLUDED.number_of_openings,
    website_link            = EXCLUDED.website_link,
    about_the_internship    = EXCLUDED.about_the_internship,
    skills_required         = EXCLUDED.skills_required,
    who_can_apply           = EXCLUDED.who_can_apply,
    activity_on_internshala = EXCLUDED.activity_on_internshala,
    scraped_at              = EXCLUDED.scraped_at,
    loaded_at               = EXCLUDED.loaded_at
;
"""


# ── Connection ────────────────────────────────────────────────────────────────

def get_conn():
    return psycopg2.connect(
        host=PG_HOST, port=PG_PORT, dbname=PG_DB,
        user=PG_USER, password=PG_PASSWORD
    )


# ── Loader ────────────────────────────────────────────────────────────────────

def collect_json_files() -> list[Path]:
    """Return all page JSON files sorted by date then page number."""
    files = sorted(
        DATA_LAKE_DIR.rglob("page_*.json"),
        key=lambda p: (p.parent.parts, p.name)
    )
    logger.info("Found %d JSON file(s) to load", len(files))
    return files


def load_file(conn, path: Path) -> int:
    """Load one JSON file into Postgres. Returns number of rows upserted."""
    with open(path, encoding="utf-8") as fh:
        records = json.load(fh)

    loaded_at = datetime.now(timezone.utc).isoformat()
    for r in records:
        r["loaded_at"] = loaded_at
        # Ensure every key exists (guard against older files missing new fields)
        r.setdefault("scraped_at", None)

    with conn.cursor() as cur:
        psycopg2.extras.execute_batch(cur, UPSERT_SQL, records, page_size=100)
    conn.commit()
    logger.info("  Loaded %d rows from %s", len(records), path.name)
    return len(records)


def run(files: list[Path] | None = None) -> int:
    """
    Load data lake JSON files into Postgres.
    Pass *files* explicitly (for Airflow XCom integration) or let it auto-discover.
    Returns total rows upserted.
    """
    files = files or collect_json_files()
    if not files:
        logger.warning("No JSON files found in data lake – nothing to load")
        return 0

    conn = get_conn()
    total = 0
    try:
        for path in files:
            total += load_file(conn, path)
    finally:
        conn.close()

    logger.info("DB load complete. Total rows upserted: %d", total)
    return total


if __name__ == "__main__":
    run()