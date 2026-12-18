import datetime as dt
import decimal

import pandas as pd
import pytest

from mbongo_ingest.lake import bronze_path, to_parquet_bytes
from mbongo_ingest.normalize import (
    arrow_schema,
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
            "type": ["PRIJEM", "VYDAJ"],
            "operation": ["VKLAD", None],
            "amount": [decimal.Decimal("100.5"), decimal.Decimal("20")],
            "balance": [100.5, 80.5],
            "k_symbol": [" UROK ", ""],
            "bank": [None, "YZ"],
            "account": [None, 41403269],
        }
    )
    out = normalize(raw, "trans", ("date",))
    assert str(out["account"].dtype) == "Int64"
    assert out["amount"].dtype == "float64"
    assert out.loc[0, "k_symbol"] == "UROK"
    assert pd.isna(out.loc[1, "k_symbol"])
    assert out.loc[0, "date"] == dt.date(1993, 1, 1)
    assert len(to_parquet_bytes(out, arrow_schema("trans"))) > 0


def test_empty_partner_account_keeps_integer_type():
    # un mois où aucune transaction n'a de compte partenaire
    raw = pd.DataFrame(
        {
            "trans_id": ["1"],
            "account_id": ["10"],
            "date": ["930101"],
            "type": ["PRIJEM"],
            "operation": ["VKLAD"],
            "amount": ["700.00"],
            "balance": ["700.00"],
            "k_symbol": [""],
            "bank": [""],
            "account": [""],
        }
    )
    out = normalize(raw, "trans")
    assert str(out["account"].dtype) == "Int64"
    assert to_parquet_bytes(out, arrow_schema("trans"))


def test_original_files_district_and_card():
    district = pd.DataFrame(
        {"A1": ["1"], "A2": ["Hl.m. Praha"], "A3": ["Prague"], **{f"A{i}": ["?"] for i in range(4, 17)}}
    )
    out = normalize(district, "district")
    assert out.loc[0, "district_id"] == 1
    assert pd.isna(out.loc[0, "a12"])  # '?' devient vide
    card = pd.DataFrame(
        {"card_id": ["1005"], "disp_id": ["9285"], "type": ["classic"], "issued": ["931107 00:00:00"]}
    )
    assert normalize(card, "card").loc[0, "issued"] == dt.date(1993, 11, 7)


def test_missing_column_is_reported():
    with pytest.raises(ValueError, match="Colonnes absentes"):
        normalize(pd.DataFrame({"loan_id": [1]}), "loan")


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
