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
    """Convertit 930705, '930705' ou '931107 00:00:00' en date.

    La base d'origine stocke les dates sur six chiffres (AAMMJJ), parfois
    suivies d'une heure toujours à minuit. Toutes les années sont 19xx.
    """
    if value is None or (isinstance(value, float) and pd.isna(value)) or value is pd.NA:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value).strip().split(" ")[0].split(".")[0]
    if not text:
        return None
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


def _clean_text(value):
    if value is None or value is pd.NA or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    return text or None


def _cast(series: pd.Series, kind: str) -> pd.Series:
    if kind == "date":
        return series.map(parse_yymmdd).astype(object)
    if kind == "string":
        return series.map(_clean_text).astype(object)
    # nombres : '?' ou '' deviennent vides au lieu de faire échouer le chargement
    numeric = pd.to_numeric(series.map(_clean_text), errors="coerce")
    if kind == "Int64":
        return numeric.round().astype("Int64")
    return numeric.astype("float64")


def normalize(df: pd.DataFrame, table: str, date_columns: tuple[str, ...] = ()) -> pd.DataFrame:
    """Applique le contrat de schéma de la table (voir tables.SCHEMAS)."""
    from .tables import SCHEMAS

    out = df.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]

    # Fichiers d'origine : la clé des districts s'appelle A1.
    if table == "district" and "a1" in out.columns and "district_id" not in out.columns:
        out = out.rename(columns={"a1": "district_id"})

    # Fichiers d'origine : birth_number au lieu de gender et birth_date.
    if table == "client" and "birth_number" in out.columns and "birth_date" not in out.columns:
        decoded = out["birth_number"].map(split_birth_number)
        out["gender"] = decoded.map(lambda pair: pair[0])
        out["birth_date"] = decoded.map(lambda pair: pair[1])

    schema = SCHEMAS[table]
    missing = [c for c in schema if c not in out.columns]
    if missing:
        raise ValueError(f"Colonnes absentes dans {table} : {missing}")

    result = pd.DataFrame({column: _cast(out[column], kind) for column, kind in schema.items()})
    result["_ingested_at"] = pd.Timestamp.now(tz="UTC")
    result["_source_table"] = table
    return result


def arrow_schema(table: str):
    """Schéma Arrow fixe, pour que chaque fichier Parquet ait les mêmes types."""
    import pyarrow as pa

    from .tables import SCHEMAS

    mapping = {"Int64": pa.int64(), "float64": pa.float64(), "string": pa.string(), "date": pa.date32()}
    fields = [pa.field(c, mapping[k]) for c, k in SCHEMAS[table].items()]
    fields += [pa.field("_ingested_at", pa.timestamp("us", tz="UTC")), pa.field("_source_table", pa.string())]
    return pa.schema(fields)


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
