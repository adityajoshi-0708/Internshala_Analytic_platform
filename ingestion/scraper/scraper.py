"""
ingestion/scraper/scraper.py
─────────────────────────────
Orchestrates the full scrape:

  1. Discover total pages
  2. For each page  →  fetch listing  →  parse card stubs
  3. For each stub  →  fetch detail   →  parse full record
  4. Batch-save page records to data lake (JSON)

Called by:
  • python -m ingestion.scraper.scraper          (CLI / cron)
  • ingestion/run_scraper.py                     (Docker CMD)
  • orchestration/dags/pipeline_dag.py           (Airflow)
"""

import logging
import logging.config
from pathlib import Path

from ingestion.config.settings import BASE_URL, START_PAGE, LOG_DIR
from ingestion.scraper.http_client import fetch, FetchError
from ingestion.scraper.parser import (
    parse_total_pages,
    parse_listing_page,
    parse_detail_page,
)
from ingestion.scraper.storage import save_page, save_raw_html

# ── Logging setup (shared with Airflow when imported as a module) ─────────────
logging.config.dictConfig({
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "detailed": {
            "format": "%(asctime)s [%(levelname)s] %(name)s – %(message)s"
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "detailed",
        },
        "file": {
            "class": "logging.FileHandler",
            "filename": str(LOG_DIR / "scraper.log"),
            "formatter": "detailed",
        },
    },
    "root": {"level": "INFO", "handlers": ["console", "file"]},
})

logger = logging.getLogger(__name__)


# ── Core functions ────────────────────────────────────────────────────────────

def discover_pages() -> int:
    """Return total number of listing pages on Internshala."""
    logger.info("Discovering total pages …")
    html = fetch(f"{BASE_URL}/internships/")
    save_raw_html(html, "home")
    total = parse_total_pages(html)
    logger.info("Total pages: %d", total)
    return total


def scrape_page(page_number: int) -> list[dict]:
    """
    Scrape one listing page end-to-end.
    Returns the list of fully-enriched records saved for that page.
    """
    page_url = f"{BASE_URL}/internships/page-{page_number}"
    logger.info("=== Page %d ===  %s", page_number, page_url)

    # 1. Fetch & parse listing
    try:
        listing_html = fetch(page_url)
    except FetchError as e:
        logger.warning("Skipping page %d: %s", page_number, e)
        return []

    save_raw_html(listing_html, f"listing_page_{page_number:04d}")
    stubs = parse_listing_page(listing_html, page_number)
    logger.info("  Found %d internships on page %d", len(stubs), page_number)

    # 2. Fetch & parse each detail page
    records: list[dict] = []
    for idx, stub in enumerate(stubs, start=1):
        detail_url = stub["detail_url"]
        try:
            detail_html = fetch(detail_url)
        except FetchError as e:
            logger.warning("  [%d/%d] Skipped %s – %s", idx, len(stubs), detail_url, e)
            continue

        save_raw_html(detail_html, f"detail_page{page_number:04d}_card{idx:03d}")

        record = parse_detail_page(detail_html, detail_url)
        records.append(record)
        logger.info("  [%d/%d] ✓  %s @ %s", idx, len(stubs), record.get("name"), record.get("company_name"))

    # 3. Persist to data lake
    if records:
        save_page(records, page_number)

    logger.info("  Page %d complete – %d records saved\n", page_number, len(records))
    return records


def run(start_page: int = START_PAGE, end_page: int | None = None) -> None:
    """
    Entry-point for CLI, Docker, and Airflow.

    Args:
        start_page: Resume from this page (set in config or .env).
        end_page:   Inclusive last page; None = auto-discover.
    """
    total = end_page or discover_pages()
    logger.info("Scraping pages %d → %d", start_page, total)

    all_records: list[dict] = []
    for pg in range(start_page, total + 1):
        page_records = scrape_page(pg)
        all_records.extend(page_records)

    logger.info("Scraping complete. Total records: %d", len(all_records))


# ── CLI entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Internshala scraper")
    ap.add_argument("--start", type=int, default=START_PAGE, help="Start page (default: %(default)s)")
    ap.add_argument("--end",   type=int, default=None,        help="End page   (default: auto-discover)")
    args = ap.parse_args()

    run(start_page=args.start, end_page=args.end)