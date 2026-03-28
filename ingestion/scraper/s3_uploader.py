"""
ingestion/scraper/s3_uploader.py
──────────────────────────────────
Uploads local data-lake files to S3 WITHOUT Airflow.
Uses boto3 directly (same logic as Airflow's S3Hook under the hood).

Two upload functions:
  • upload_html()        →  s3://bucket/html/YYYY-MM-DD/filename.html
  • upload_parsed_json() →  s3://bucket/parsed/YYYY/MM/DD/filename.json
  • upload_all()         →  scans local data_lake and uploads everything new

Credentials are read from configs/.env (never hardcoded).

Usage (CLI):
  python -m ingestion.scraper.s3_uploader --type all
  python -m ingestion.scraper.s3_uploader --type html
  python -m ingestion.scraper.s3_uploader --type json
"""

import logging
import argparse
from datetime import datetime, timezone
from pathlib import Path
from load_dotenv import load_dotenv
import boto3
from botocore.exceptions import BotoCoreError, ClientError

from ingestion.config.settings import (
    DATA_LAKE_DIR,
    AWS_BUCKET,
    AWS_REGION,
)
from ingestion.config.aws_settings import (
    AWS_ACCESS_KEY_ID,
    AWS_SECRET_ACCESS_KEY,
    S3_HTML_PREFIX,
    S3_JSON_PREFIX,
)

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)


# ── S3 client (singleton) ─────────────────────────────────────────────────────

def _get_s3_client():
    """
    Returns an authenticated boto3 S3 client.
    Reads credentials from environment / .env via aws_settings.py.
    """
    return boto3.client(
        "s3",
        region_name=AWS_REGION,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    )


# ── Core upload helper ────────────────────────────────────────────────────────

def _upload_file(s3, local_path: Path, s3_key: str) -> bool:
    """
    Upload one file to S3.
    Returns True on success, False on failure (never raises).
    """
    try:
        s3.upload_file(
            Filename=str(local_path),
            Bucket=AWS_BUCKET,
            Key=s3_key,
            ExtraArgs={"ServerSideEncryption": "AES256"},
        )
        logger.info("  ✓  s3://%s/%s", AWS_BUCKET, s3_key)
        return True
    except (BotoCoreError, ClientError) as e:
        logger.error("  ✗  Failed to upload %s → %s: %s", local_path.name, s3_key, e)
        return False


# ── HTML uploader ─────────────────────────────────────────────────────────────

def upload_html(date_str: str | None = None) -> dict:
    """
    Upload raw HTML files from:
      data_lake/raw/html/

    To S3:
      s3://bucket/html/YYYY-MM-DD/filename.html

    Args:
        date_str: Override date folder (default = today, format YYYY-MM-DD)

    Returns dict with keys: uploaded, failed, skipped
    """
    today = date_str or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    html_dir = DATA_LAKE_DIR / "html"

    if not html_dir.exists():
        logger.warning("HTML directory not found: %s", html_dir)
        return {"uploaded": 0, "failed": 0, "skipped": 0}

    html_files = sorted(html_dir.glob("*.html"))
    if not html_files:
        logger.info("No HTML files found in %s", html_dir)
        return {"uploaded": 0, "failed": 0, "skipped": 0}

    s3 = _get_s3_client()
    stats = {"uploaded": 0, "failed": 0, "skipped": 0}

    logger.info("Uploading %d HTML files → s3://%s/%s/%s/",
                len(html_files), AWS_BUCKET, S3_HTML_PREFIX, today)

    for path in html_files:
        s3_key = f"{S3_HTML_PREFIX}/{today}/{path.name}"
        ok = _upload_file(s3, path, s3_key)
        if ok:
            stats["uploaded"] += 1
        else:
            stats["failed"] += 1

    logger.info("HTML upload done: %s", stats)
    return stats


# ── JSON uploader ─────────────────────────────────────────────────────────────

def upload_parsed_json(year: str | None = None,
                       month: str | None = None,
                       day: str | None = None) -> dict:
    """
    Upload parsed JSON files from:
      data_lake/raw/YYYY/MM/DD/page_XXXX.json

    To S3:
      s3://bucket/parsed/YYYY/MM/DD/page_XXXX.json

    Mirrors the exact same date-partitioned structure locally → in S3.
    If year/month/day are None, uploads ALL date partitions found.

    Returns dict with keys: uploaded, failed, skipped
    """
    s3 = _get_s3_client()
    stats = {"uploaded": 0, "failed": 0, "skipped": 0}

    # Build search root: either specific date or all dates
    if year and month and day:
        search_root = DATA_LAKE_DIR / year / month / day
        json_files = sorted(search_root.glob("page_*.json")) if search_root.exists() else []
    else:
        # All page JSON files under data_lake/raw/YYYY/MM/DD/
        json_files = sorted(DATA_LAKE_DIR.rglob("page_*.json"))

    if not json_files:
        logger.info("No JSON files found to upload")
        return stats

    logger.info("Uploading %d JSON files → s3://%s/%s/",
                len(json_files), AWS_BUCKET, S3_JSON_PREFIX)

    for path in json_files:
        # Reconstruct relative path: YYYY/MM/DD/page_XXXX.json
        try:
            relative = path.relative_to(DATA_LAKE_DIR)
        except ValueError:
            relative = path.name

        s3_key = f"{S3_JSON_PREFIX}/{relative}"
        ok = _upload_file(s3, path, s3_key)
        if ok:
            stats["uploaded"] += 1
        else:
            stats["failed"] += 1

    logger.info("JSON upload done: %s", stats)
    return stats


# ── Upload everything ─────────────────────────────────────────────────────────

def upload_all() -> dict:
    """Upload both HTML and JSON in one shot."""
    html_stats = upload_html()
    json_stats  = upload_parsed_json()
    return {
        "html":  html_stats,
        "json":  json_stats,
        "total_uploaded": html_stats["uploaded"] + json_stats["uploaded"],
        "total_failed":   html_stats["failed"]   + json_stats["failed"],
    }


# ── CLI entry-point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Upload data-lake files to S3")
    ap.add_argument(
        "--type",
        choices=["html", "json", "all"],
        default="all",
        help="What to upload (default: all)",
    )
    ap.add_argument("--date",  default=None, help="Date for HTML folder YYYY-MM-DD")
    ap.add_argument("--year",  default=None, help="Year  for JSON partition")
    ap.add_argument("--month", default=None, help="Month for JSON partition")
    ap.add_argument("--day",   default=None, help="Day   for JSON partition")
    args = ap.parse_args()

    if args.type == "html":
        result = upload_html(date_str=args.date)
    elif args.type == "json":
        result = upload_parsed_json(year=args.year, month=args.month, day=args.day)
    else:
        result = upload_all()

    print("\n── Result ───────────────────────────────")
    import json
    print(json.dumps(result, indent=2))