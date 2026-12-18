"""Test de bout en bout de l'ingestion, sans cloud : GCS et BigQuery sont simulés."""

import io

import pyarrow.parquet as pq
import pytest

from mbongo_ingest import run

TRANS_ASC = """"trans_id";"account_id";"date";"type";"operation";"amount";"balance";"k_symbol";"bank";"account"
695247;2378;930101;"PRIJEM";"VKLAD";700.0;700.0;"";"";
171812;576;930101;"PRIJEM";"VKLAD";900.0;900.0;"";"";
207264;704;930201;"VYDAJ";"PREVOD NA UCET";100.0;800.0;"SIPO";"YZ";87144583
"""

LOAN_ASC = """"loan_id";"account_id";"date";"amount";"duration";"payments";"status"
5314;1787;930705;96396;12;8033.0;"B"
5316;1801;930711;165960;36;4610.0;"A"
"""


@pytest.fixture
def fake_cloud(monkeypatch, tmp_path):
    (tmp_path / "trans.asc").write_text(TRANS_ASC)
    (tmp_path / "loan.asc").write_text(LOAN_ASC)
    monkeypatch.setenv("GCP_PROJECT_ID", "test-projet")
    monkeypatch.setenv("GCS_BUCKET", "test-bucket")
    monkeypatch.setenv("SOURCE_MODE", "csv")
    monkeypatch.setenv("SOURCE_CSV_DIR", str(tmp_path))

    uploads, loads = {}, []
    monkeypatch.setattr(
        run.lake, "upload", lambda bucket, path, payload: uploads.setdefault(path, payload) and path
    )
    monkeypatch.setattr(run.warehouse, "load_transactions_month", lambda *a: loads.append(a))
    return uploads, loads


def test_one_month_goes_to_its_own_partition(fake_cloud):
    uploads, loads = fake_cloud
    settings = run.Settings.from_env()

    rows = run.ingest_transactions_month(settings, "1993-01")

    assert rows == 2
    path = "bronze/trans/year=1993/month=01/trans_1993_01.parquet"
    table = pq.read_table(io.BytesIO(uploads[path]))
    assert table.num_rows == 2
    assert str(table.schema.field("date").type) == "date32[day]"
    assert loads[0][3] == "1993-01"


def test_empty_month_is_skipped(fake_cloud):
    uploads, loads = fake_cloud
    settings = run.Settings.from_env()
    assert run.ingest_transactions_month(settings, "1998-06") == 0
    assert uploads == {} and loads == []
