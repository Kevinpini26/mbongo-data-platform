"""Chargement des fichiers Parquet du lac vers BigQuery (dataset brut)."""

from __future__ import annotations

import logging

import pandas as pd

log = logging.getLogger(__name__)


def _client(project: str, location: str):
    from google.cloud import bigquery

    return bigquery.Client(project=project, location=location)


def load_reference(project: str, dataset: str, table: str, uri: str, location: str) -> int:
    """Référentiel : la table est remplacée en entier (WRITE_TRUNCATE)."""
    from google.cloud import bigquery

    client = _client(project, location)
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    destination = f"{project}.{dataset}.{table}"
    client.load_table_from_uri(uri, destination, job_config=job_config).result()
    rows = client.get_table(destination).num_rows
    log.info("%s chargée : %s lignes", destination, rows)
    return rows


def load_transactions_month(project: str, dataset: str, uri: str, month: str, location: str) -> None:
    """Transactions : on efface le mois puis on l'ajoute.

    Deux passages sur le même mois donnent donc le même résultat (idempotence).
    Au tout premier chargement, la table est créée partitionnée par mois sur
    la colonne `date` et clusterisée par `account_id`.
    """
    from google.api_core.exceptions import NotFound
    from google.cloud import bigquery

    client = _client(project, location)
    table_id = f"{project}.{dataset}.trans"
    start = pd.Period(month, freq="M").start_time.date()
    end = (pd.Period(month, freq="M") + 1).start_time.date()

    try:
        client.get_table(table_id)
        delete = client.query(
            f"DELETE FROM `{table_id}` WHERE date >= @start AND date < @end",
            job_config=bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("start", "DATE", start),
                    bigquery.ScalarQueryParameter("end", "DATE", end),
                ]
            ),
        )
        delete.result()
        log.info("Mois %s : %s anciennes lignes effacées", month, delete.num_dml_affected_rows)
    except NotFound:
        log.info("Table %s absente, elle sera créée", table_id)

    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        time_partitioning=bigquery.TimePartitioning(type_=bigquery.TimePartitioningType.MONTH, field="date"),
        clustering_fields=["account_id"],
    )
    client.load_table_from_uri(uri, table_id, job_config=job_config).result()
    log.info("Mois %s chargé dans %s", month, table_id)
