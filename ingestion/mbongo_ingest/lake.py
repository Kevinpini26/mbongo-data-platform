"""Écriture dans le Data Lake (couche Bronze, Parquet sur Google Cloud Storage)."""

from __future__ import annotations

import io
import logging

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

log = logging.getLogger(__name__)


def bronze_path(table: str, month: str | None = None) -> str:
    """Chemin de l'objet dans le bucket.

    Référentiels : bronze/<table>/<table>.parquet
    Transactions : bronze/trans/year=1997/month=03/trans_1997_03.parquet
    Le chemin est déterministe : relancer le même mois écrase le même fichier,
    ce qui rend le chargement idempotent.
    """
    if month is None:
        return f"bronze/{table}/{table}.parquet"
    year, mon = month.split("-")
    return f"bronze/{table}/year={year}/month={mon}/{table}_{year}_{mon}.parquet"


def to_parquet_bytes(df: pd.DataFrame, schema: pa.Schema | None = None) -> bytes:
    table = pa.Table.from_pandas(df, schema=schema, preserve_index=False)
    buffer = io.BytesIO()
    pq.write_table(table, buffer, compression="snappy")
    return buffer.getvalue()


def upload(bucket_name: str, path: str, payload: bytes) -> str:
    from google.cloud import storage

    client = storage.Client()
    blob = client.bucket(bucket_name).blob(path)
    blob.upload_from_string(payload, content_type="application/octet-stream")
    uri = f"gs://{bucket_name}/{path}"
    log.info("Écrit %s (%.1f Ko)", uri, len(payload) / 1024)
    return uri
