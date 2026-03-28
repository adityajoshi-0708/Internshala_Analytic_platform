"""
orchestration/dags/pipeline_dag.py
────────────────────────────────────
Airflow DAG:   internship_pipeline
Schedule:      Daily at 02:00 UTC

Tasks
─────
scrape   →  fetch all pages from Internshala, write JSON to data lake
load_db  →  read JSON files, upsert to Postgres raw.internships
dbt_run  →  run dbt transformations (staging → marts)

The DAG is designed to be re-run safely (idempotent upserts in db_loader).
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator

# ── DAG definition ────────────────────────────────────────────────────────────
default_args = {
    "owner":            "data-team",
    "depends_on_past":  False,
    "retries":          2,
    "retry_delay":      timedelta(minutes=5),
    "email_on_failure": False,
}

with DAG(
    dag_id="internship_pipeline",
    default_args=default_args,
    description="Scrape Internshala → data lake → Postgres → dbt",
    schedule_interval="0 2 * * *",   # daily 02:00 UTC
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["internships", "scraping"],
) as dag:

    # ── Task 1: scrape ────────────────────────────────────────────────────────
    def _scrape(**context):
        from ingestion.scraper.scraper import run as scraper_run
        scraper_run()

    scrape = PythonOperator(
        task_id="scrape",
        python_callable=_scrape,
    )

    # ── Task 2: load to Postgres ──────────────────────────────────────────────
    def _load_db(**context):
        from warehouse.db_loader import run as loader_run
        loader_run()

    load_db = PythonOperator(
        task_id="load_db",
        python_callable=_load_db,
    )

    # ── Task 3: dbt transformations ───────────────────────────────────────────
    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command="cd /opt/airflow/dags/../transformation && dbt run --profiles-dir .",
    )

    # ── Dependency chain ──────────────────────────────────────────────────────
    scrape >> load_db >> dbt_run