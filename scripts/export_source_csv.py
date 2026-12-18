"""Sauvegarde locale de la base source, pour le mode SOURCE_MODE=csv.

À lancer une fois quand le serveur répond :
    docker run --rm --env-file .env -v "$PWD/data/raw:/data/raw" mbongo-pipeline:latest \
        python /app/scripts/export_source_csv.py
"""

import os
import sys

sys.path.insert(0, "/app")

from mbongo_ingest.config import Settings  # noqa: E402
from mbongo_ingest.source import read_full_table  # noqa: E402
from mbongo_ingest.tables import TABLES  # noqa: E402


def main() -> None:
    os.environ.setdefault("GCP_PROJECT_ID", "export-local")
    os.environ.setdefault("GCS_BUCKET", "export-local")
    settings = Settings.from_env()
    out_dir = os.getenv("SOURCE_CSV_DIR", "/data/raw")
    os.makedirs(out_dir, exist_ok=True)
    for name in TABLES:
        df = read_full_table(settings, name)
        path = os.path.join(out_dir, f"{name}.csv")
        df.to_csv(path, index=False)
        print(f"{name}: {len(df)} lignes -> {path}")


if __name__ == "__main__":
    main()
