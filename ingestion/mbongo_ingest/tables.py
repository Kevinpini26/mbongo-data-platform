"""Description des tables de la banque source (jeu PKDD'99 « Berka »).

Huit tables. Seule `trans` (environ 1,05 million de lignes) est chargée mois
par mois ; les autres sont des référentiels rechargés en entier à chaque passage.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SourceTable:
    name: str  # nom dans la base source
    key: str  # clé primaire attendue
    date_columns: tuple[str, ...] = field(default_factory=tuple)
    incremental: bool = False  # True = chargé par partition mensuelle


TABLES: dict[str, SourceTable] = {
    "district": SourceTable("district", "district_id"),
    "account": SourceTable("account", "account_id", ("date",)),
    "client": SourceTable("client", "client_id", ("birth_date",)),
    "disp": SourceTable("disp", "disp_id"),
    "card": SourceTable("card", "card_id", ("issued",)),
    "loan": SourceTable("loan", "loan_id", ("date",)),
    "order": SourceTable("order", "order_id"),
    "trans": SourceTable("trans", "trans_id", ("date",), incremental=True),
}

REFERENCE_TABLES = [t for t in TABLES.values() if not t.incremental]
TRANSACTION_TABLE = TABLES["trans"]

# Période couverte par les transactions de la banque.
FIRST_MONTH = "1993-01"
LAST_MONTH = "1998-12"
