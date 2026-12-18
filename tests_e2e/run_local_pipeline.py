"""Test de bout en bout du pipeline, sans compte cloud.

Ce que le script fait :
1. lance l'ingestion réelle (mode csv) sur les fichiers d'origine de la banque ;
   Cloud Storage est remplacé par un dossier local ;
2. vérifie que les 72 fichiers Parquet mensuels ont exactement le même schéma ;
3. charge les Parquet dans DuckDB, qui joue le rôle de BigQuery ;
4. compile le projet dbt, traduit chaque modèle du SQL BigQuery vers DuckDB
   (sqlglot), construit les tables dans l'ordre du graphe, puis lance tous
   les tests dbt.

Usage :
    python tests_e2e/run_local_pipeline.py --data /chemin/vers/les/fichiers/asc
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "tests_e2e" / "_work"
sys.path.insert(0, str(ROOT / "ingestion"))


def step(title: str) -> None:
    print(f"\n=== {title}", flush=True)


def run_ingestion(data_dir: Path) -> Path:
    import pyarrow.parquet as pq

    from mbongo_ingest import run
    from mbongo_ingest.normalize import month_range

    lake = WORK / "lake"
    os.environ.update(GCP_PROJECT_ID="e2e", GCS_BUCKET="e2e", SOURCE_MODE="csv", SOURCE_CSV_DIR=str(data_dir))

    def fake_upload(bucket: str, path: str, payload: bytes) -> str:
        target = lake / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        return str(target)

    run.lake.upload = fake_upload
    run.warehouse.load_reference = lambda *a, **k: 0
    run.warehouse.load_transactions_month = lambda *a, **k: None
    settings = run.Settings.from_env()

    step("Ingestion des 7 tables de référence")
    run.ingest_references(settings)

    step("Ingestion des transactions, mois par mois (1993-01 à 1998-12)")
    total = 0
    for month in month_range("1993-01", "1998-12"):
        total += run.ingest_transactions_month(settings, month)
    print(f"{total} transactions écrites")

    step("Contrôle : même schéma Parquet pour tous les mois")
    files = sorted((lake / "bronze" / "trans").rglob("*.parquet"))
    schemas = {str(pq.read_schema(f).remove_metadata()) for f in files}
    print(f"{len(files)} fichiers mensuels, {len(schemas)} schéma(s) distinct(s)")
    assert len(files) == 72, "il manque des mois"
    assert len(schemas) == 1, "le schéma change d'un mois à l'autre"

    step("Contrôle : idempotence (on relance mars 1997)")
    path = lake / "bronze/trans/year=1997/month=03/trans_1997_03.parquet"
    before = pq.read_table(path).num_rows
    run.ingest_transactions_month(settings, "1997-03")
    assert pq.read_table(path).num_rows == before
    print(f"mars 1997 : {before} lignes avant, {before} après la relance")
    return lake


def load_duckdb(lake: Path, db_path: Path) -> None:
    import duckdb

    step("Chargement dans DuckDB (à la place de BigQuery)")
    con = duckdb.connect(str(db_path))
    con.execute("create schema if not exists mbongo_raw")
    for table in ["district", "account", "client", "disp", "card", "loan", "order"]:
        target = "orders" if table == "order" else table
        f = lake / "bronze" / table / f"{table}.parquet"
        con.execute(f"create or replace table mbongo_raw.{target} as select * from read_parquet('{f}')")
    con.execute(
        "create or replace table mbongo_raw.trans as select * from "
        f"read_parquet('{lake}/bronze/trans/*/*/*.parquet')"
    )
    for name, n in con.execute(
        "select table_name, estimated_size from duckdb_tables() where schema_name='mbongo_raw' order by 1"
    ).fetchall():
        print(f"  mbongo_raw.{name}: {n} lignes")
    con.close()


def compile_dbt(db_path: Path) -> dict:
    step("Compilation du projet dbt")
    profiles = WORK / "profiles"
    profiles.mkdir(parents=True, exist_ok=True)
    (profiles / "profiles.yml").write_text(
        f"mbongo:\n  target: e2e\n  outputs:\n    e2e:\n      type: duckdb\n      path: {db_path}\n"
    )
    env = {
        **os.environ,
        "DBT_PROFILES_DIR": str(profiles),
        "GCP_PROJECT_ID": db_path.stem,
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
    }
    subprocess.run(
        ["dbt", "compile", "--target-path", str(WORK / "target"), "--quiet"],
        cwd=ROOT / "dbt",
        env=env,
        check=True,
    )
    return json.loads((WORK / "target" / "manifest.json").read_text())


def to_duckdb(sql: str) -> str:
    import sqlglot

    return sqlglot.transpile(sql, read="bigquery", write="duckdb")[0]


def build_and_test(manifest: dict, db_path: Path) -> None:
    import duckdb

    con = duckdb.connect(str(db_path))
    nodes = manifest["nodes"]
    models = {k: v for k, v in nodes.items() if v["resource_type"] == "model"}

    # ordre topologique
    order, seen = [], set()

    def visit(key: str) -> None:
        if key in seen or key not in models:
            return
        seen.add(key)
        for dep in models[key]["depends_on"]["nodes"]:
            visit(dep)
        order.append(key)

    for key in sorted(models):
        visit(key)

    step(f"Construction des {len(order)} modèles dbt")
    for key in order:
        node = models[key]
        schema, name = node["schema"], node["alias"]
        con.execute(f"create schema if not exists {schema}")
        sql = to_duckdb(node["compiled_code"])
        t0 = time.time()
        con.execute(f"create or replace table {schema}.{name} as {sql}")
        n = con.execute(f"select count(*) from {schema}.{name}").fetchone()[0]
        print(f"  OK  {schema}.{name:<26} {n:>9} lignes  ({time.time() - t0:.1f} s)")

    tests = {k: v for k, v in nodes.items() if v["resource_type"] == "test"}
    step(f"Exécution des {len(tests)} tests dbt")
    failures = []
    for key in sorted(tests):
        node = tests[key]
        sql = to_duckdb(node["compiled_code"])
        n = con.execute(f"select count(*) from ({sql}) t").fetchone()[0]
        severity = node["config"].get("severity", "error").lower()
        status = "PASS" if n == 0 else ("WARN" if severity == "warn" else "FAIL")
        if status != "PASS":
            failures.append((status, node["name"], n))
        print(f"  {status}  {node['name']}" + (f"  ({n} lignes en erreur)" if n else ""))

    hard = [f for f in failures if f[0] == "FAIL"]
    step(f"Résultat : {len(tests) - len(failures)} PASS, {len(failures) - len(hard)} WARN, {len(hard)} FAIL")
    con.close()
    if hard:
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    args = parser.parse_args()

    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    db_path = WORK / "e2e.duckdb"

    lake = run_ingestion(args.data.resolve())
    load_duckdb(lake, db_path)
    manifest = compile_dbt(db_path)
    build_and_test(manifest, db_path)


if __name__ == "__main__":
    main()
