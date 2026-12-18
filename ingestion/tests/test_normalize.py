import datetime as dt
import decimal

import pandas as pd
import pytest

from mbongo_ingest.lake import bronze_path, to_parquet_bytes
from mbongo_ingest.normalize import (
    month_range,
    normalize,
    parse_yymmdd,
    replay_month,
    split_birth_number,
)


def test_parse_yymmdd_from_int_and_str():
    assert parse_yymmdd(930705) == dt.date(1993, 7, 5)
    assert parse_yymmdd("981231") == dt.date(1998, 12, 31)


def test_parse_yymmdd_keeps_real_dates():
    assert parse_yymmdd(dt.date(1995, 3, 1)) == dt.date(1995, 3, 1)
    assert parse_yymmdd(dt.datetime(1995, 3, 1, 10, 0)) == dt.date(1995, 3, 1)
    assert parse_yymmdd(None) is None


def test_birth_number_man_and_woman():
    assert split_birth_number(706213) == ("F", dt.date(1970, 12, 13))
    assert split_birth_number(450204) == ("M", dt.date(1945, 2, 4))


def test_normalize_client_with_birth_number():
    raw = pd.DataFrame({"CLIENT_ID": [1, 2], "birth_number": [706213, 450204], "district_id": [18, 1]})
    out = normalize(raw, "client", ("birth_date",))
    assert list(out["gender"]) == ["F", "M"]
    assert out.loc[0, "birth_date"] == dt.date(1970, 12, 13)
    assert "birth_number" not in out.columns
    assert "client_id" in out.columns


def test_normalize_numbers_are_stable():
    raw = pd.DataFrame(
        {
            "trans_id": [1, 2],
            "account_id": [10, 11],
            "date": [930101, 930102],
            "amount": [decimal.Decimal("100.5"), decimal.Decimal(20)],
            "account": [None, 41403269],
            "k_symbol": [" UROK ", ""],
        }
    )
    out = normalize(raw, "trans", ("date",))
    assert str(out["account"].dtype) == "Int64"
    assert out["amount"].dtype == "float64"
    assert out.loc[0, "k_symbol"] == "UROK"
    assert pd.isna(out.loc[1, "k_symbol"])
    # le fichier Parquet doit pouvoir être produit sans erreur
    assert len(to_parquet_bytes(out)) > 0


def test_month_range():
    assert month_range("1993-11", "1994-02") == ["1993-11", "1993-12", "1994-01", "1994-02"]
    with pytest.raises(ValueError):
        month_range("1994-02", "1993-11")


def test_replay_month_shifts_calendar():
    assert replay_month(dt.date(2026, 12, 18), 28) == "1998-11"
    assert replay_month(dt.date(2027, 1, 5), 28) == "1998-12"


def test_bronze_path_is_deterministic():
    assert bronze_path("trans", "1997-03") == "bronze/trans/year=1997/month=03/trans_1997_03.parquet"
    assert bronze_path("loan") == "bronze/loan/loan.parquet"
