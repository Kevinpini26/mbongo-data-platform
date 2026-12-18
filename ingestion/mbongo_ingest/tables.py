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

# Contrat de schéma : chaque table sort de l'ingestion avec exactement ces
# colonnes et ces types, quel que soit le mois ou le mode de lecture
# (MySQL ou CSV). Un mois sans aucun numéro de compte partenaire, par
# exemple, garde quand même la colonne `account` en entier.
ID, NUM, TXT, DATE = "Int64", "float64", "string", "date"

SCHEMAS: dict[str, dict[str, str]] = {
    "district": {
        "district_id": ID,
        "a2": TXT,
        "a3": TXT,
        **{f"a{i}": NUM for i in range(4, 17)},
    },
    "account": {"account_id": ID, "district_id": ID, "frequency": TXT, "date": DATE},
    "client": {"client_id": ID, "gender": TXT, "birth_date": DATE, "district_id": ID},
    "disp": {"disp_id": ID, "client_id": ID, "account_id": ID, "type": TXT},
    "card": {"card_id": ID, "disp_id": ID, "type": TXT, "issued": DATE},
    "loan": {
        "loan_id": ID,
        "account_id": ID,
        "date": DATE,
        "amount": NUM,
        "duration": ID,
        "payments": NUM,
        "status": TXT,
    },
    "order": {
        "order_id": ID,
        "account_id": ID,
        "bank_to": TXT,
        "account_to": ID,
        "amount": NUM,
        "k_symbol": TXT,
    },
    "trans": {
        "trans_id": ID,
        "account_id": ID,
        "date": DATE,
        "type": TXT,
        "operation": TXT,
        "amount": NUM,
        "balance": NUM,
        "k_symbol": TXT,
        "bank": TXT,
        "account": ID,
    },
}

REFERENCE_TABLES = [t for t in TABLES.values() if not t.incremental]
TRANSACTION_TABLE = TABLES["trans"]

# Période couverte par les transactions de la banque.
FIRST_MONTH = "1993-01"
LAST_MONTH = "1998-12"
