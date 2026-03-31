from airflow.providers.amazon.aws.hooks.s3 import S3Hook
import os
from datetime import datetime

# ========================
# CONFIG
# ========================
AWS_CONN_ID = "aws_default"
BUCKET_NAME = "intershala"

BASE_PATH = "/opt/airflow/data_lake/raw"

HTML_DIR = os.path.join(BASE_PATH, "html")

# ✅ dynamic date (year/month/day)
CURRENT_DATE = datetime.now().strftime("%Y/%m/%d")
JSON_DIR = os.path.join(BASE_PATH, CURRENT_DATE)

# S3 paths
S3_HTML_PREFIX = f"raw/html/{CURRENT_DATE}/"
S3_JSON_PREFIX = f"raw/parsed/{CURRENT_DATE}/"

# ========================
# FUNCTION
# ========================
def upload_html_and_json_to_s3():
    hook = S3Hook(aws_conn_id=AWS_CONN_ID)

    # -------- HTML Upload --------
    if os.path.exists(HTML_DIR):
        for file_name in os.listdir(HTML_DIR):
            if file_name.endswith(".html"):
                local_path = os.path.join(HTML_DIR, file_name)
                s3_key = f"{S3_HTML_PREFIX}{file_name}"

                hook.load_file(
                    filename=local_path,
                    key=s3_key,
                    bucket_name=BUCKET_NAME,
                    replace=True
                )

                print(f"✅ Uploaded HTML → {s3_key}")
    else:
        print(f"❌ HTML folder not found: {HTML_DIR}")

    # -------- JSON Upload --------
    if os.path.exists(JSON_DIR):
        for file_name in os.listdir(JSON_DIR):
            if file_name.endswith(".json"):
                local_path = os.path.join(JSON_DIR, file_name)
                s3_key = f"{S3_JSON_PREFIX}{file_name}"

                hook.load_file(
                    filename=local_path,
                    key=s3_key,
                    bucket_name=BUCKET_NAME,
                    replace=True
                )

                print(f"✅ Uploaded JSON → {s3_key}")
    else:
        print(f"❌ JSON folder not found: {JSON_DIR}")


# ========================
# RUN
# ========================
if __name__ == "__main__":
    upload_html_and_json_to_s3()