from airflow.sdk import dag, task
from airflow.operators.bash import BashOperator
import pendulum
from load_to_s3.load_to_s3 import upload_html_and_json_to_s3
from s3_to_postgres.s3_to_postgres import load_json_from_s3_to_postgres
@dag(
    start_date=pendulum.today("Asia/Kolkata"),
    schedule=None,
    catchup=False
)
def load_to_s3_dag():
    @task
    def load_to_s3_task():
        upload_html_and_json_to_s3()
        
    @task
    def load_to_postgres_task():
        load_json_from_s3_to_postgres()
    
    @task.bash
    def bronze_internship_dbt_task():
        return "cd /opt/airflow/intern_shala && dbt run --target docker --profiles-dir /home/airflow/.dbt"
        
    load_to_s3_task() >> load_to_postgres_task()>> bronze_internship_dbt_task()
    
load_to_s3_dag = load_to_s3_dag()