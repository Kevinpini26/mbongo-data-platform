"""Lecture de la base bancaire opérationnelle.

Mode « mysql » : la base publique PKDD'99 hébergée par l'Université technique
tchèque (relational.fel.cvut.cz, accès en lecture seule, compte invité).
Mode « csv »   : un export local des mêmes tables, utile si le serveur
est injoignable le jour de la démo.
"""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from functools import lru_cache

import pandas as pd

from .config import Settings

log = logging.getLogger(__name__)


@contextmanager
def _connection(settings: Settings):
    import pymysql  # import local : inutile en mode csv

    conn = pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database=settings.db_name,
        connect_timeout=30,
        read_timeout=600,
    )
    try:
        yield conn
    finally:
        conn.close()


def _read_sql(settings: Settings, query: str, params: tuple = ()) -> pd.DataFrame:
    with _connection(settings) as conn, conn.cursor() as cur:
        cur.execute(query, params)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchall()
    return pd.DataFrame(list(rows), columns=columns)


@lru_cache(maxsize=2)
def _read_csv_file(path: str) -> pd.DataFrame:
    # Les fichiers .asc d'origine sont séparés par des points-virgules.
    sep = ";" if path.endswith(".asc") else ","
    return pd.read_csv(path, sep=sep, dtype=str, keep_default_na=False)


def _read_csv(settings: Settings, table: str) -> pd.DataFrame:
    for name in (f"{table}.csv", f"{table}.asc"):
        path = os.path.join(settings.csv_dir, name)
        if os.path.exists(path):
            return _read_csv_file(path)
    raise FileNotFoundError(f"Aucun fichier pour la table {table} dans {settings.csv_dir}")


def read_full_table(settings: Settings, table: str) -> pd.DataFrame:
    log.info("Lecture complète de %s (mode %s)", table, settings.source_mode)
    if settings.source_mode == "csv":
        return _read_csv(settings, table)
    return _read_sql(settings, f"SELECT * FROM `{table}`")


def read_transactions_month(settings: Settings, month: str) -> pd.DataFrame:
    """Transactions d'un seul mois (AAAA-MM)."""
    start = pd.Period(month, freq="M").start_time.date()
    end = (pd.Period(month, freq="M") + 1).start_time.date()
    log.info("Lecture des transactions du mois %s", month)
    if settings.source_mode == "csv":
        df = _read_csv(settings, "trans")
        from .normalize import parse_yymmdd

        dates = pd.to_datetime(df["date"].map(parse_yymmdd))
        return df[(dates >= pd.Timestamp(start)) & (dates < pd.Timestamp(end))]
    return _read_sql(
        settings,
        "SELECT * FROM `trans` WHERE `date` >= %s AND `date` < %s",
        (start, end),
    )
