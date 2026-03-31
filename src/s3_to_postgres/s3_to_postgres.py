import json
import boto3
import io
from datetime import datetime
from airflow.providers.amazon.aws.hooks.s3 import S3Hook
from airflow.providers.postgres.hooks.postgres import PostgresHook

BUCKET_NAME = "intershala"
S3_PREFIX = "raw/parsed"  # internshala/raw/parsed/YYYY/MM/DD/
POSTGRES_CONN_ID = "postgres_default"
AWS_CONN_ID = "aws_default"
TABLE_NAME = "raw_internships"

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS raw_internships (
    id                      SERIAL PRIMARY KEY,
    name                    TEXT,
    company_name            TEXT,
    location                TEXT,
    start_date              TEXT,
    apply_by                TEXT,
    stipend                 TEXT,
    applicants              TEXT,
    duration                TEXT,
    number_of_openings      TEXT,
    website_link            TEXT,
    about_the_internship    TEXT,
    skills_required         TEXT,
    who_can_apply           TEXT,
    activity_on_internshala TEXT,
    detail_url              TEXT UNIQUE,   -- deduplication ke liye
    scraped_at              TIMESTAMP,
    loaded_at               TIMESTAMP DEFAULT NOW()
);
"""

def get_s3_prefix_for_today():
    """Aaj ki date ka S3 prefix banao — internshala/raw/parsed/2026/03/30/"""
    today = datetime.utcnow()
    return f"{S3_PREFIX}/{today.year}/{today.month:02d}/{today.day:02d}/"

def load_json_from_s3_to_postgres():
    # --- Hooks initialize karo ---
    s3_hook = S3Hook(aws_conn_id=AWS_CONN_ID)
    pg_hook = PostgresHook(postgres_conn_id=POSTGRES_CONN_ID)

    # --- Table banao agar exist nahi karti ---
    pg_hook.run(CREATE_TABLE_SQL)
    print("Table ready ✅")

    # --- Aaj ka S3 prefix ---
    prefix = get_s3_prefix_for_today()
    print(f"S3 prefix: s3://{BUCKET_NAME}/{prefix}")

    # --- Uss prefix ke andar saari keys list karo ---
    keys = s3_hook.list_keys(bucket_name=BUCKET_NAME, prefix=prefix)

    if not keys:
        print(f"Koi JSON file nahi mili: {prefix}")
        return

    print(f"{len(keys)} file(s) mili S3 pe")

    total_inserted = 0

    for key in keys:
        if not key.endswith(".json"):
            continue

        print(f"Processing: {key}")

        # --- S3 se file read karo ---
        s3_obj = s3_hook.get_key(key=key, bucket_name=BUCKET_NAME)
        content = s3_obj.get()["Body"].read().decode("utf-8")
        records = json.loads(content)  # list of dicts

        if not records:
            print(f"Empty file skip: {key}")
            continue

        # --- Postgres mein insert karo ---
        conn = pg_hook.get_conn()
        cursor = conn.cursor()

        insert_sql = """
            INSERT INTO raw_internships (
                name, company_name, location, start_date, apply_by,
                stipend, applicants, duration, number_of_openings,
                website_link, about_the_internship, skills_required,
                who_can_apply, activity_on_internshala, detail_url, scraped_at
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s
            )
            ON CONFLICT (detail_url) DO NOTHING;  -- duplicate skip karo
        """

        for record in records:
            cursor.execute(insert_sql, (
                record.get("name"),
                record.get("company_name"),
                record.get("location"),
                record.get("start_date"),
                record.get("apply_by"),
                record.get("stipend"),
                record.get("applicants"),
                record.get("duration"),
                record.get("number_of_openings"),
                record.get("website_link"),
                record.get("about_the_internship"),
                record.get("skills_required"),
                record.get("who_can_apply"),
                record.get("activity_on_internshala"),
                record.get("detail_url"),
                record.get("scraped_at"),
            ))

        conn.commit()
        cursor.close()
        conn.close()

        total_inserted += len(records)
        print(f"  ✅ {len(records)} records inserted from {key}")

    print(f"\n🎉 Total inserted: {total_inserted} records")


if __name__ == "__main__":
    load_json_from_s3_to_postgres()