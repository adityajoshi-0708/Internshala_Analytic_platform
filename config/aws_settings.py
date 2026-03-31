"""
ingestion/config/aws_settings.py
──────────────────────────────────
AWS credentials and S3 path configuration.
All values come from configs/.env — nothing is hardcoded here.

S3 bucket structure produced by s3_uploader.py:

  s3://YOUR_BUCKET/
  ├── html/                         ← raw HTML pages (for debugging/reparse)
  │   └── YYYY-MM-DD/
  │       ├── home.html
  │       ├── listing_page_0001.html
  │       └── detail_page0001_card001.html
  │
  └── parsed/                       ← cleaned JSON from data_lake/raw/
      └── YYYY/
          └── MM/
              └── DD/
                  └── page_0001.json
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / "configs" / ".env")

# ── Credentials (read from .env) ──────────────────────────────────────────────
AWS_ACCESS_KEY_ID     = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")

# ── S3 folder prefixes (top-level "folders" inside the bucket) ────────────────
S3_HTML_PREFIX   = os.getenv("S3_HTML_PREFIX",   "html")
S3_JSON_PREFIX   = os.getenv("S3_JSON_PREFIX",   "parsed")