"""Point d'entrée de l'ingestion, appelé par Kestra ou à la main.

Exemples :
    python -m mbongo_ingest.run references
    python -m mbongo_ingest.run transactions --month 1997-03
    python -m mbongo_ingest.run transactions --start 1993-01 --end 1998-12
    python -m mbongo_ingest.run scheduled
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys

from . import lake, source, warehouse
from .config import Settings, bootstrap_gcp_credentials
from .normalize import arrow_schema, month_range, normalize, replay_month
from .tables import FIRST_MONTH, LAST_MONTH, REFERENCE_TABLES, TRANSACTION_TABLE

log = logging.getLogger("mbongo_ingest")


def ingest_references(settings: Settings) -> None:
    for table in REFERENCE_TABLES:
        raw = source.read_full_table(settings, table.name)
        df = normalize(raw, table.name, table.date_columns)
        if df[table.key].duplicated().any():
            raise ValueError(f"Clé {table.key} en double dans {table.name}")
        payload = lake.to_parquet_bytes(df, arrow_schema(table.name))
        uri = lake.upload(settings.bucket, lake.bronze_path(table.name), payload)
        # `order` est un mot réservé en SQL : on le renomme côté entrepôt.
        target = "orders" if table.name == "order" else table.name
        warehouse.load_reference(
            settings.gcp_project, settings.raw_dataset, target, uri, settings.gcp_location
        )


def ingest_transactions_month(settings: Settings, month: str) -> int:
    t = TRANSACTION_TABLE
    raw = source.read_transactions_month(settings, month)
    if raw.empty:
        log.warning("Aucune transaction pour %s, rien à charger", month)
        return 0
    df = normalize(raw, t.name, t.date_columns)
    payload = lake.to_parquet_bytes(df, arrow_schema(t.name))
    uri = lake.upload(settings.bucket, lake.bronze_path(t.name, month), payload)
    warehouse.load_transactions_month(
        settings.gcp_project, settings.raw_dataset, uri, month, settings.gcp_location
    )
    return len(df)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingestion de la banque Mbongo")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("references", help="Recharge les 7 tables de référence")
    tr = sub.add_parser("transactions", help="Charge un ou plusieurs mois de transactions")
    tr.add_argument("--month", help="AAAA-MM")
    tr.add_argument("--start", default=FIRST_MONTH)
    tr.add_argument("--end", default=LAST_MONTH)
    sub.add_parser("scheduled", help="Mois rejoué selon REPLAY_OFFSET_YEARS")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    bootstrap_gcp_credentials()
    settings = Settings.from_env()

    if args.command == "references":
        ingest_references(settings)
    elif args.command == "transactions":
        months = [args.month] if args.month else month_range(args.start, args.end)
        total = sum(ingest_transactions_month(settings, m) for m in months)
        log.info("%s mois traités, %s transactions", len(months), total)
    elif args.command == "scheduled":
        month = replay_month(dt.date.today(), settings.replay_offset_years)
        log.info("Exécution planifiée : mois rejoué %s", month)
        ingest_transactions_month(settings, month)
    return 0


if __name__ == "__main__":
    sys.exit(main())
