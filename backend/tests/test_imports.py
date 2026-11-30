"""Import API: upload -> mapping -> preview -> commit."""

import io

import pytest
from openpyxl import Workbook

from app import importer

CSV = (
    b"Tanggal;Keterangan;Nominal;Kategori\n"
    b"13/11/2026;Gaji November;8.000.000,00;Salary\n"
    b"15/11/2026;Makan siang;-45.000;Food & Groceries\n"
    b"15/11/2026;Makan siang;-45.000;Food & Groceries\n"  # in-file duplicate
    b"03/04/2026;Ambigu;-10.000;\n"  # ambiguous date
    b"17/11/2026;Rusak;abc;\n"  # bad amount
    b";;;\n"  # empty row, skipped
)


@pytest.fixture
def acc(alice):
    return alice.post(alice.w("/accounts"), {"name": "BCA", "account_type": "bank"})


def mapping(acc, **kw):
    return {"date_column": "Tanggal", "amount_column": "Nominal", "description_column": "Keterangan",
            "category_column": "Kategori", "default_account_id": acc["id"],
            "decimal_separator": ",", **kw}


def run_preview(alice, acc, data=CSV, name="mutasi.csv", **kw):
    job = alice.upload(name, data)
    alice.post(alice.w(f"/imports/{job['id']}/mapping"), mapping(acc, **kw), expect=200)
    return alice.post(alice.w(f"/imports/{job['id']}/preview"), expect=200)


def test_full_csv_flow(alice, acc):
    job = alice.upload("../mutasi rekening.csv", CSV)
    assert job["file_type"] == "csv" and job["filename"] == "mutasi rekening.csv"
    st = alice.get(alice.w(f"/imports/{job['id']}"))
    assert st["columns"] == ["Tanggal", "Keterangan", "Nominal", "Kategori"]
    assert st["sample_rows"][0][1] == "Gaji November"

    alice.post(alice.w(f"/imports/{job['id']}/mapping"), mapping(acc), expect=200)
    pv = alice.post(alice.w(f"/imports/{job['id']}/preview"), expect=200)
    assert (pv["total_rows"], pv["ready_rows"], pv["duplicate_rows"], pv["invalid_rows"]) == (5, 2, 1, 2)
    # nothing is written before commit
    assert alice.get(alice.w("/transactions"))["total"] == 0

    errs = alice.get(alice.w(f"/imports/{job['id']}/errors"))["items"]
    assert [(e["row_number"], e["errors"]) for e in errs] == [
        (5, ["DATE_AMBIGUOUS"]), (6, ["AMOUNT_INVALID"])]
    dup = alice.get(alice.w(f"/imports/{job['id']}/rows"), params={"status": "duplicate"})["items"][0]
    assert dup["row_number"] == 4 and dup["duplicate_of"] == "row:3"

    done = alice.commit(job["id"])
    assert done["status"] == "committed" and done["committed_rows"] == 2
    txs = alice.get(alice.w("/transactions"))["items"]
    assert sorted((t["transaction_type"], t["amount"], t["source"]) for t in txs) == [
        ("expense", "45000.00", "import"), ("income", "8000000.00", "import")]
    s = alice.get(alice.w("/analytics/summary"), params={"from": "2026-11-01", "to": "2026-11-30"})
    assert s["total_expense"] == "45000.00"


def test_commit_is_idempotent_and_requires_confirmation(alice, acc):
    pv = run_preview(alice, acc)
    r = alice.c.post(f"/api/v1{alice.w(f'/imports/{pv['id']}/commit')}", headers=alice.h,
                     json={"confirm": True})
    assert r.status_code == 400  # no Idempotency-Key
    alice._call("POST", alice.w(f"/imports/{pv['id']}/commit"), 422, json={"confirm": False})
    alice.commit(pv["id"], key="abc")
    again = alice.commit(pv["id"], key="abc")  # retried request: same result, no new rows
    assert again["committed_rows"] == 2
    assert alice.get(alice.w("/transactions"))["total"] == 2
    alice.commit(pv["id"], key="other", expect=409)


def test_duplicates_against_ledger_need_explicit_inclusion(alice, acc):
    alice.commit(run_preview(alice, acc)["id"])
    pv = run_preview(alice, acc)  # same file again
    assert pv["ready_rows"] == 0 and pv["duplicate_rows"] == 3
    rows = alice.get(alice.w(f"/imports/{pv['id']}/rows"), params={"status": "duplicate"})["items"]
    assert all(r["duplicate_of"].startswith(("tx:", "row:")) for r in rows)
    assert alice.upload("mutasi.csv", CSV)["previously_imported"] is True
    done = alice.commit(pv["id"], include_duplicate_rows=[2])  # user keeps one on purpose
    assert done["committed_rows"] == 1
    assert alice.get(alice.w("/transactions"))["total"] == 3


def test_xlsx_sheet_and_header_row_and_formulas_not_executed(alice, acc):
    wb = Workbook()
    wb.active.title = "Notes"
    ws = wb.create_sheet("Mutasi")
    ws.append(["Laporan rekening"])  # title row above the header
    ws.append(["Date", "Description", "Debit", "Credit"])
    ws.append(["2026-11-02", "Token listrik", 150000, None])
    ws.append(["2026-11-03", "=HYPERLINK(\"http://evil\",\"x\")", None, "=1+1"])
    buf = io.BytesIO()
    wb.save(buf)
    job = alice.upload("bank.xlsx", buf.getvalue())
    assert job["sheets"] == ["Notes", "Mutasi"]
    st = alice.get(alice.w(f"/imports/{job['id']}"), params={"sheet": "Mutasi", "header_row": 2})
    assert st["columns"] == ["Date", "Description", "Debit", "Credit"]
    alice.post(alice.w(f"/imports/{job['id']}/mapping"), {
        "sheet": "Mutasi", "header_row": 2, "date_column": "Date", "description_column": "Description",
        "debit_column": "Debit", "credit_column": "Credit", "default_account_id": acc["id"]}, expect=200)
    pv = alice.post(alice.w(f"/imports/{job['id']}/preview"), expect=200)
    assert (pv["ready_rows"], pv["invalid_rows"]) == (1, 1)
    bad = alice.get(alice.w(f"/imports/{job['id']}/errors"))["items"][0]
    # Formula cells have no cached value: they are read as empty, never evaluated.
    assert bad["errors"] == ["AMOUNT_MISSING"] and bad["payload"]["description"] is None


@pytest.mark.parametrize("name,data,status,code", [
    ("x.txt", b"a,b", 415, "UNSUPPORTED_FORMAT"),
    ("x.xlsx", b"not a zip", 422, "FILE_SIGNATURE_MISMATCH"),
    ("x.csv", b"\x00\x01binary", 422, "FILE_SIGNATURE_MISMATCH"),
    ("x.csv", b"   ", 422, "FILE_EMPTY"),
    ("x.csv", b"a" * (importer.MAX_BYTES + 1), 413, "FILE_TOO_LARGE"),
])
def test_rejected_uploads(alice, name, data, status, code):
    assert alice.upload(name, data, expect=status)["error"]["code"] == code


def test_too_many_rows(alice, acc, monkeypatch):
    monkeypatch.setattr(importer, "MAX_ROWS", 3)
    job = alice.upload("m.csv", CSV)
    r = alice.post(alice.w(f"/imports/{job['id']}/mapping"), mapping(acc), expect=422)
    assert r["error"]["code"] == "TOO_MANY_ROWS"


def test_mapping_validation(alice, bob, acc):
    job = alice.upload("m.csv", CSV)
    p = alice.w(f"/imports/{job['id']}/mapping")
    assert alice.post(p, mapping(acc, date_column="Nope"), expect=422)["error"]["code"] == "COLUMN_NOT_FOUND"
    alice.post(p, {**mapping(acc), "debit_column": "Nominal"}, expect=422)  # amount and debit both
    other = bob.post(bob.w("/accounts"), {"name": "B", "account_type": "cash"})
    assert alice.post(p, mapping(other), expect=422)["error"]["code"] == "INVALID_ACCOUNT"
    alice.post(alice.w(f"/imports/{job['id']}/preview"), expect=409)  # not mapped yet


def test_import_workspace_isolation_and_roles(alice, bob, acc):
    pv = run_preview(alice, acc)
    bob.get(alice.w(f"/imports/{pv['id']}"), expect=403)
    bob.get(bob.w(f"/imports/{pv['id']}"), expect=404)
    r = bob.c.post(f"/api/v1{alice.w('/imports')}", headers=bob.h, files={"file": ("a.csv", CSV)})
    assert r.status_code == 403
    hh = alice.post("/workspaces", {"name": "Home", "workspace_type": "household"})
    alice.post(f"/workspaces/{hh['id']}/invitations", {"email": "bob@example.com", "role": "viewer"})
    bob.post(f"/workspaces/{hh['id']}/invitations/accept", expect=204)
    r = bob.c.post(f"/api/v1/workspaces/{hh['id']}/imports", headers=bob.h,
                   files={"file": ("a.csv", CSV)})
    assert r.status_code == 403  # viewers cannot import


def test_cancel_drops_staged_rows(alice, acc):
    pv = run_preview(alice, acc)
    alice.delete(alice.w(f"/imports/{pv['id']}"))
    st = alice.get(alice.w(f"/imports/{pv['id']}"))
    assert st["status"] == "cancelled"
    assert alice.get(alice.w(f"/imports/{pv['id']}/rows"))["total"] == 0
    alice.commit(pv["id"], expect=409)
