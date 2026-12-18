# Image unique du pipeline : ingestion Python + projet dbt.
# Kestra lance cette image pour chaque tâche (plugin Docker).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    DBT_PROFILES_DIR=/app/dbt \
    DBT_SEND_ANONYMOUS_USAGE_STATS=false

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY ingestion/requirements.txt /tmp/req-ingest.txt
RUN pip install --no-cache-dir -r /tmp/req-ingest.txt "dbt-core>=1.10,<1.13" "dbt-bigquery>=1.10,<1.13"

COPY ingestion/mbongo_ingest /app/mbongo_ingest
COPY dbt /app/dbt
COPY ml /app/ml
COPY scripts/export_source_csv.py /app/scripts/export_source_csv.py
COPY scripts/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh \
    && useradd --create-home pipeline \
    && chown -R pipeline /app
USER pipeline

ENTRYPOINT ["entrypoint.sh"]
CMD ["python", "-m", "mbongo_ingest.run", "--help"]
