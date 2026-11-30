"""Unit tests for parsing/normalization (no DB)."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from app.importer import (
    ImportFileError,
    Lookups,
    detect_type,
    fingerprint,
    headers_and_rows,
    normalize_row,
    parse_amount,
    parse_date,
    sanitize_filename,
)


@pytest.mark.parametrize("raw,fmt,expected", [
    ("2026-11-30", "auto", (date(2026, 11, 30), None)),
    ("30/11/2026", "auto", (date(2026, 11, 30), None)),
    ("11/30/2026", "auto", (date(2026, 11, 30), None)),
    ("03/04/2026", "auto", (None, "DATE_AMBIGUOUS")),
    ("03/04/2026", "DMY", (date(2026, 4, 3), None)),
    ("03/04/2026", "MDY", (date(2026, 3, 4), None)),
    ("05.05.26", "auto", (date(2026, 5, 5), None)),
    ("31/02/2026", "DMY", (None, "DATE_INVALID")),
    ("kemarin", "auto", (None, "DATE_INVALID")),
    ("", "auto", (None, "DATE_MISSING")),
    (datetime(2026, 1, 2, 9, 0), "auto", (date(2026, 1, 2), None)),
])
def test_parse_date(raw, fmt, expected):
    assert parse_date(raw, fmt) == expected


@pytest.mark.parametrize("raw,sep,expected", [
    ("Rp1.250.000,50", ",", (Decimal("1250000.50"), None)),
    ("1,250,000.50", ".", (Decimal("1250000.50"), None)),
    ("(45.000)", ",", (Decimal("-45000.00"), None)),
    ("12.500-", ",", (Decimal("-12500.00"), None)),
    ("-12.5", ".", (Decimal("-12.50"), None)),
    (45000, ".", (Decimal("45000.00"), None)),
    (12.345, ".", (None, "AMOUNT_PRECISION")),
    ("0", ".", (None, "AMOUNT_ZERO")),
    ("abc", ".", (None, "AMOUNT_INVALID")),
    ("1e9", ".", (None, "AMOUNT_INVALID")),
    ("NaN", ".", (None, "AMOUNT_INVALID")),
    (None, ".", (None, "AMOUNT_MISSING")),
])
def test_parse_amount(raw, sep, expected):
    assert parse_amount(raw, sep) == expected


def test_detect_type_checks_signature_and_extension():
    assert detect_type("a.csv", b"a,b\n1,2") == "csv"
    for name, data, code in [
        ("a.xlsx", b"a,b\n1,2", "FILE_SIGNATURE_MISMATCH"),
        ("a.csv", b"PK\x03\x04junk", "FILE_SIGNATURE_MISMATCH"),
        ("a.xlsx", b"PK\x03\x04junk", "FILE_UNREADABLE"),
        ("a.exe", b"MZ", "UNSUPPORTED_FORMAT"),
    ]:
        with pytest.raises(ImportFileError) as e:
            detect_type(name, data)
        assert e.value.code == code


def test_sanitize_filename():
    assert sanitize_filename("../../etc/pass wd<script>.csv") == "pass wd_script_.csv"
    assert sanitize_filename(None) == "upload"


def test_headers_dedupe_and_skip_empty_rows():
    cols, rows = headers_and_rows([["title"], ["A", "A", None], [None, ""], ["1", "2", "3"]], 2)
    assert cols == ["A", "A (2)", "Column 3"]
    assert rows == [(4, {"A": "1", "A (2)": "2", "Column 3": "3"})]


BASE = {"date_column": "d", "amount_column": "a", "debit_column": None, "credit_column": None,
        "type_column": None, "description_column": "desc", "category_column": "cat",
        "account_column": None, "notes_column": None, "date_format": "auto",
        "decimal_separator": ".", "amount_sign": "signed"}
LK = Lookups(accounts={"bca": "acc-bca"}, categories={("expense", "food"): "cat-food"},
             default_account_id="acc-default", today=date(2026, 11, 30))


def test_normalize_signed_amount_and_category():
    p, errs, warns = normalize_row({"d": "2026-11-01", "a": "-45000", "desc": " Lunch ", "cat": "FOOD"}, BASE, LK)
    assert errs == [] and warns == []
    assert p == {"transaction_date": "2026-11-01", "amount": "45000.00", "transaction_type": "expense",
                 "account_id": "acc-default", "category_id": "cat-food", "description": "Lunch", "notes": None}
    p, _, warns = normalize_row({"d": "2026-11-01", "a": "100", "cat": "Mystery"}, BASE, LK)
    assert p["transaction_type"] == "income" and warns == ["CATEGORY_UNMATCHED"]


def test_normalize_debit_credit_rules():
    m = {**BASE, "amount_column": None, "debit_column": "dr", "credit_column": "cr"}
    p, errs, _ = normalize_row({"d": "2026-11-01", "dr": "", "cr": "500"}, m, LK)
    assert errs == [] and p["transaction_type"] == "income"
    _, errs, _ = normalize_row({"d": "2026-11-01", "dr": "1", "cr": "2"}, m, LK)
    assert errs == ["BOTH_DEBIT_CREDIT"]
    _, errs, _ = normalize_row({"d": "2026-11-01", "dr": None, "cr": None}, m, LK)
    assert errs == ["AMOUNT_MISSING"]


def test_normalize_type_column_account_column_and_bounds():
    m = {**BASE, "type_column": "t", "account_column": "acc"}
    p, errs, _ = normalize_row({"d": "2026-11-01", "a": "10", "t": "Pengeluaran", "acc": "BCA"}, m, LK)
    assert errs == [] and p["transaction_type"] == "expense" and p["account_id"] == "acc-bca"
    _, errs, _ = normalize_row({"d": "1999-12-31", "a": "10", "t": "?", "acc": "Mandiri"}, m, LK)
    assert errs == ["DATE_OUT_OF_RANGE", "TYPE_UNKNOWN", "ACCOUNT_UNKNOWN"]
    _, errs, _ = normalize_row({"d": "2026-11-01", "a": "10", "t": "transfer", "acc": "bca"}, m, LK)
    assert errs == ["TRANSFER_NOT_SUPPORTED"]


def test_fingerprint_normalizes_description_and_amount():
    a = {"account_id": "x", "transaction_date": "2026-11-01", "transaction_type": "expense",
         "amount": "45000", "description": "Lunch  at  Warung"}
    b = {**a, "amount": "45000.00", "description": "lunch at warung"}
    assert fingerprint(a, True) == fingerprint(b, True)
    assert fingerprint(a, True) != fingerprint({**b, "description": "Dinner"}, True)
    assert fingerprint(a, False) == fingerprint({**b, "description": "Dinner"}, False)
