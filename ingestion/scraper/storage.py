"""
ingestion/scraper/storage.py
─────────────────────────────
Saves scraped records to the data lake.

LOCAL  →  data_lake/raw/YYYY/MM/DD/page_{n}.json   (always)
S3     →  s3://{bucket}/raw/YYYY/MM/DD/page_{n}.json  (when USE_S3=true)

Raw HTML pages are optionally saved to  data_lake/raw/html/  for debugging.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ingestion.config.settings import DATA_LAKE_DIR, USE_S3, AWS_BUCKET, AWS_REGION, SAVE_RAW_HTML

logger = logging.getLogger(__name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _today_path() -> Path:
    """data_lake/raw/YYYY/MM/DD/"""
    now = datetime.now(timezone.utc)
    p = DATA_LAKE_DIR / now.strftime("%Y") / now.strftime("%m") / now.strftime("%d")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Public API ────────────────────────────────────────────────────────────────

def save_page(records: list[dict], page_number: int) -> Path:
    """
    Persist a list of internship dicts for one page.
    Adds  scraped_at  timestamp to every record.
    Returns the local file path written.
    """
    ts = _utc_now()
    for r in records:
        r.setdefault("scraped_at", ts)

    out_path = _today_path() / f"page_{page_number:04d}.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(records, fh, ensure_ascii=False, indent=2)

    logger.info("Saved %d records → %s", len(records), out_path)

    if USE_S3:
        _upload_to_s3(out_path)

    return out_path


def save_raw_html(html: str, label: str) -> Optional[Path]:
    """Optionally dump raw HTML for debugging (controlled by SAVE_RAW_HTML)."""
    if not SAVE_RAW_HTML:
        return None
    html_dir = DATA_LAKE_DIR / "html"
    html_dir.mkdir(parents=True, exist_ok=True)
    safe_label = label.replace("/", "_").replace(":", "_")
    path = html_dir / f"{safe_label}.html"
    path.write_text(html, encoding="utf-8")
    return path


def _upload_to_s3(local_path: Path) -> None:
    """Upload *local_path* to S3 mirroring the local directory structure."""
    try:
        import boto3
        s3 = boto3.client("s3", region_name=AWS_REGION)
        # e.g.  raw/2024/07/15/page_0001.json
        key = str(local_path.relative_to(DATA_LAKE_DIR.parent))
        s3.upload_file(str(local_path), AWS_BUCKET, key)
        logger.info("Uploaded to s3://%s/%s", AWS_BUCKET, key)
    except ImportError:
        logger.error("boto3 not installed – skipping S3 upload")
    except Exception as e:
        logger.error("S3 upload failed: %s", e)