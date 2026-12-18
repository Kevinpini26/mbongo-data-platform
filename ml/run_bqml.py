"""Entraîne le modèle de risque, affiche son évaluation et note les prêts en cours."""

import logging
import os
from pathlib import Path

from google.cloud import bigquery

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("bqml")

HERE = Path(__file__).parent


def render(name: str, project: str, marts: str) -> str:
    return (HERE / name).read_text(encoding="utf-8").format(project=project, marts=marts)


def main() -> None:
    project = os.environ["GCP_PROJECT_ID"]
    marts = os.getenv("BQ_DATASET_MARTS", "mbongo_marts")
    client = bigquery.Client(project=project, location=os.getenv("GCP_LOCATION", "EU"))

    log.info("Entraînement du modèle loan_default_model")
    client.query(render("train_loan_default.sql", project, marts)).result()

    evaluation = client.query(
        f"select * from ml.evaluate(model `{project}.{marts}.loan_default_model`)"
    ).to_dataframe()
    log.info("Évaluation :\n%s", evaluation.T.to_string())

    log.info("Notation des prêts en cours")
    client.query(render("score_running_loans.sql", project, marts)).result()
    log.info("Table %s.%s.mart_loan_risk_scores prête", project, marts)


if __name__ == "__main__":
    main()
