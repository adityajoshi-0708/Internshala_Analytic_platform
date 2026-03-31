FROM apache/airflow:3.1.6

USER airflow

RUN pip install --no-cache-dir \
    pyarrow \
    apache-airflow-providers-amazon \
    dbt-core \
    dbt-postgres==1.10.0 \
    psycopg2-binary \
    apache-airflow-providers-postgres