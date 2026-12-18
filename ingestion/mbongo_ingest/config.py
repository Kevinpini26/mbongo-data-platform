"""Lecture de la configuration depuis les variables d'environnement.

Aucune valeur sensible n'est écrite ici : tout vient du fichier .env (non versionné)
ou des secrets Kestra.
"""

from __future__ import annotations

import base64
import json
import os
import tempfile
from dataclasses import dataclass


def _env(name: str, default: str | None = None, required: bool = False) -> str:
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(f"Variable d'environnement manquante : {name}")
    return value or ""


@dataclass(frozen=True)
class Settings:
    gcp_project: str
    gcp_location: str
    bucket: str
    raw_dataset: str
    source_mode: str  # "mysql" ou "csv"
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    csv_dir: str
    replay_offset_years: int

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            gcp_project=_env("GCP_PROJECT_ID", required=True),
            gcp_location=_env("GCP_LOCATION", "EU"),
            bucket=_env("GCS_BUCKET", required=True),
            raw_dataset=_env("BQ_DATASET_RAW", "mbongo_raw"),
            source_mode=_env("SOURCE_MODE", "mysql").lower(),
            db_host=_env("SOURCE_DB_HOST", "relational.fel.cvut.cz"),
            db_port=int(_env("SOURCE_DB_PORT", "3306")),
            db_user=_env("SOURCE_DB_USER", "guest"),
            db_password=_env("SOURCE_DB_PASSWORD", ""),
            db_name=_env("SOURCE_DB_NAME", "financial"),
            csv_dir=_env("SOURCE_CSV_DIR", "/data/raw"),
            replay_offset_years=int(_env("REPLAY_OFFSET_YEARS", "28")),
        )


def bootstrap_gcp_credentials() -> None:
    """Prépare les identifiants Google.

    Dans un conteneur lancé par Kestra, la clé du compte de service arrive
    encodée en base64 dans GCP_SA_KEY_B64. On l'écrit dans un fichier temporaire
    et on pointe GOOGLE_APPLICATION_CREDENTIALS dessus. En local, si
    GOOGLE_APPLICATION_CREDENTIALS existe déjà, on ne touche à rien.
    """
    if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        return
    encoded = os.getenv("GCP_SA_KEY_B64")
    if not encoded:
        return
    content = base64.b64decode(encoded).decode("utf-8")
    json.loads(content)  # échoue tôt si la clé est mal copiée
    fd, path = tempfile.mkstemp(prefix="gcp-key-", suffix=".json")
    with os.fdopen(fd, "w") as handle:
        handle.write(content)
    os.chmod(path, 0o600)
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = path
