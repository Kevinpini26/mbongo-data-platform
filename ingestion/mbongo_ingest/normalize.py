"""Mise en forme minimale avant l'écriture en Parquet.

On reste volontairement proche de la donnée brute (couche Bronze) :
noms de colonnes en minuscules, dates au bon type, colonnes techniques
d'ingestion. Les traductions et règles métier sont faites plus loin, dans dbt.
"""

from __future__ import annotations

import datetime as dt
import re

import pandas as pd

_YYMMDD = re.compile(r"^\d{6}$")


def parse_yymmdd(value) -> dt.date | None:
    """Convertit 930705 ou '930705' en date(1993, 7, 5).

    La base d'origine stocke parfois les dates sur six chiffres. Toutes les
    années sont dans les années 1900 (clients nés entre 1911 et 1987).
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value).strip().split(".")[0]
    if _YYMMDD.match(text):
        year, month, day = 1900 + int(text[:2]), int(text[2:4]), int(text[4:6])
        return dt.date(year, month, day)
    return pd.to_datetime(text).date()


def split_birth_number(value) -> tuple[str, dt.date]:
    """Décode le « numéro de naissance » tchèque.

    Homme : AAMMJJ. Femme : AA(MM+50)JJ. Renvoie (genre, date de naissance).
    """
    text = str(int(value)).zfill(6)
    year, month, day = int(text[:2]), int(text[2:4]), int(text[4:6])
    gender = "F" if month > 50 else "M"
    if month > 50:
        month -= 50
    return gender, dt.date(1900 + year, month, day)


def normalize(df: pd.DataFrame, table: str, date_columns: tuple[str, ...]) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]

    # Certaines copies de la base gardent birth_number au lieu de gender/birth_date.
    if table == "client" and "birth_number" in out.columns and "birth_date" not in out.columns:
        decoded = out["birth_number"].map(split_birth_number)
        out["gender"] = decoded.map(lambda pair: pair[0])
        out["birth_date"] = decoded.map(lambda pair: pair[1])
        out = out.drop(columns=["birth_number"])

    for column in date_columns:
        if column in out.columns:
            # objets date Python -> type date32 en Parquet -> DATE dans BigQuery
            out[column] = out[column].map(parse_yymmdd)

    out = _coerce_numbers(out, skip=set(date_columns))

    for column in out.columns:
        if column in date_columns or pd.api.types.is_numeric_dtype(out[column]):
            continue
        out[column] = (
            out[column].map(lambda v: (v.strip() or None) if isinstance(v, str) else v).astype(object)
        )

    out["_ingested_at"] = pd.Timestamp.now(tz="UTC")
    out["_source_table"] = table
    return out


def _coerce_numbers(df: pd.DataFrame, skip: set[str]) -> pd.DataFrame:
    """Stabilise les types numériques d'un mois à l'autre.

    MySQL renvoie des Decimal, et une colonne entière avec des trous devient
    float chez pandas. Sans ce passage, le schéma Parquet changerait selon le
    mois chargé et BigQuery refuserait l'ajout.
    """
    import decimal

    for column in df.columns:
        if column in skip or column.startswith("_"):
            continue
        series = df[column]
        sample = series.dropna()
        if sample.empty:
            continue
        is_numeric_dtype = pd.api.types.is_numeric_dtype(series)
        looks_numeric = all(
            isinstance(v, (int, float, decimal.Decimal)) and not isinstance(v, bool) for v in sample.head(200)
        )
        if not (is_numeric_dtype or looks_numeric):
            continue
        numeric = pd.to_numeric(series, errors="coerce")
        is_identifier = column.endswith("_id") or column in {"account", "account_to"}
        if is_identifier:
            df[column] = numeric.astype("Int64")
        else:
            df[column] = numeric.astype("float64")
    return df


def month_range(start: str, end: str) -> list[str]:
    """Liste des mois entre deux bornes incluses, au format AAAA-MM."""
    first = pd.Period(start, freq="M")
    last = pd.Period(end, freq="M")
    if last < first:
        raise ValueError(f"Fin {end} avant le début {start}")
    return [str(p) for p in pd.period_range(first, last, freq="M")]


def replay_month(today: dt.date, offset_years: int) -> str:
    """Mois de la banque à rejouer pour une exécution planifiée.

    La banque a fermé ses livres fin 1998. Pour simuler un flux continu, on
    décale le calendrier : en décembre 2026 avec un décalage de 28 ans, on
    charge le mois précédent de 1998, soit novembre 1998.
    """
    previous = pd.Period(today, freq="M") - 1
    return str(previous - 12 * offset_years)
