"""CSV/XLSX parsing and row normalization for imports (pure functions, no DB).

Supported input (DATA_DICTIONARY.md section 6, SECURITY.md section 5):
- CSV: UTF-8 (with or without BOM), falling back to Windows-1252; delimiter auto-detected
  among , ; TAB |.
- XLSX: read with openpyxl in read-only, data-only mode, so formulas and macros are never
  executed (a formula cell yields its cached value, or nothing).
- Limits: MAX_BYTES per file, MAX_ROWS data rows, MAX_SHEETS sheets, MAX_UNZIPPED for XLSX.
"""

import csv
import hashlib
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
MAX_SHEETS = 20
MAX_UNZIPPED = 50 * 1024 * 1024  # zip-bomb guard for XLSX
MAX_COLS = 50
DESCRIPTION_MAX = 255
EARLIEST_DATE = date(2000, 1, 1)

CSV_SHEET = "CSV"


class ImportFileError(Exception):
    def __init__(self, code: str, status: int = 422):
        self.code = code
        self.status = status


def sanitize_filename(name: str | None) -> str:
    base = re.split(r"[\\/]", name or "")[-1]
    clean = re.sub(r"[^\w.\- ]", "_", base).strip(" .")[:100]
    return clean or "upload"


def detect_type(filename: str, data: bytes) -> str:
    """Extension and file signature must agree."""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "xlsx":
        if not data.startswith(b"PK\x03\x04"):
            raise ImportFileError("FILE_SIGNATURE_MISMATCH")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = z.namelist()
                if "xl/workbook.xml" not in names:
                    raise ImportFileError("FILE_SIGNATURE_MISMATCH")
                if any(n.lower().endswith(".bin") for n in names if "vba" in n.lower()):
                    raise ImportFileError("FILE_HAS_MACROS")
                if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                    raise ImportFileError("FILE_TOO_LARGE", 413)
        except zipfile.BadZipFile:
            raise ImportFileError("FILE_UNREADABLE") from None
        return "xlsx"
    if ext == "csv":
        if b"\x00" in data[:8192] or data.startswith(b"PK\x03\x04"):
            raise ImportFileError("FILE_SIGNATURE_MISMATCH")
        return "csv"
    raise ImportFileError("UNSUPPORTED_FORMAT", 415)


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def sheet_names(data: bytes, file_type: str) -> list[str]:
    if file_type == "csv":
        return [CSV_SHEET]
    wb = _workbook(data)
    try:
        names = wb.sheetnames
    finally:
        wb.close()
    if len(names) > MAX_SHEETS:
        raise ImportFileError("TOO_MANY_SHEETS")
    return names


def _workbook(data: bytes):
    from openpyxl import load_workbook

    try:
        return load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - openpyxl raises many types on malformed input
        raise ImportFileError("FILE_UNREADABLE") from None


def read_grid(data: bytes, file_type: str, sheet: str | None, max_rows: int) -> list[list]:
    """Raw cell grid (list of rows), at most max_rows rows, at most MAX_COLS columns."""
    if file_type == "csv":
        text = _decode(data)
        try:
            dialect = csv.Sniffer().sniff(text[:65536], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = []
        for row in csv.reader(io.StringIO(text), dialect):
            rows.append(row[:MAX_COLS])
            if len(rows) >= max_rows:
                break
        return rows
    wb = _workbook(data)
    try:
        if sheet not in wb.sheetnames:
            raise ImportFileError("SHEET_NOT_FOUND")
        rows = []
        for row in wb[sheet].iter_rows(values_only=True, max_col=MAX_COLS):
            cells = list(row)
            while cells and _blank(cells[-1]):  # sheets report padded empty columns
                cells.pop()
            rows.append(cells)
            if len(rows) >= max_rows:
                break
        return rows
    finally:
        wb.close()


def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def headers_and_rows(grid: list[list], header_row: int) -> tuple[list[str], list[tuple[int, dict]]]:
    """Column names from header_row (1-based) and (row_number, {column: value}) for data rows.
    Fully empty rows are skipped. Duplicate/empty headers get unique names."""
    if header_row > len(grid):
        raise ImportFileError("HEADER_ROW_OUT_OF_RANGE")
    headers, seen = [], set()
    for i, h in enumerate(grid[header_row - 1]):
        name = str(h).strip() if not _blank(h) else f"Column {i + 1}"
        base, n = name, 2
        while name in seen:
            name, n = f"{base} ({n})", n + 1
        seen.add(name)
        headers.append(name)
    rows = []
    for idx, raw in enumerate(grid[header_row:], start=header_row + 1):
        if all(_blank(v) for v in raw):
            continue
        rows.append((idx, {h: raw[i] if i < len(raw) else None for i, h in enumerate(headers)}))
    if len(rows) > MAX_ROWS:
        raise ImportFileError("TOO_MANY_ROWS")
    return headers, rows


# --- value parsing ---

def parse_date(v, fmt: str) -> tuple[date | None, str | None]:
    """Returns (date, error_code). fmt: auto | DMY | MDY | YMD.
    In auto mode a date like 03/04/2026 is rejected as ambiguous rather than guessed."""
    if _blank(v):
        return None, "DATE_MISSING"
    if isinstance(v, datetime):
        return v.date(), None
    if isinstance(v, date):
        return v, None
    s = str(v).strip().split(" ")[0].split("T")[0]
    parts = re.split(r"[/.\-]", s)
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None, "DATE_INVALID"
    a, b, c = (int(p) for p in parts)
    if len(parts[0]) == 4:
        y, m, d = a, b, c
    else:
        if fmt == "YMD":
            return None, "DATE_INVALID"
        y = c + 2000 if len(parts[2]) == 2 else c
        if fmt == "DMY":
            d, m = a, b
        elif fmt == "MDY":
            m, d = a, b
        elif a > 12 >= b:
            d, m = a, b
        elif b > 12 >= a:
            m, d = a, b
        elif a == b:
            d = m = a
        else:
            return None, "DATE_AMBIGUOUS"
    try:
        return date(y, m, d), None
    except ValueError:
        return None, "DATE_INVALID"


def parse_amount(v, decimal_sep: str) -> tuple[Decimal | None, str | None]:
    """Signed decimal from numbers or text like 'Rp1.250.000,50', '(45,000.00)', '-12.5'."""
    if _blank(v):
        return None, "AMOUNT_MISSING"
    if isinstance(v, bool):
        return None, "AMOUNT_INVALID"
    if isinstance(v, (int, float, Decimal)):
        d = Decimal(str(v))
    else:
        s = re.sub(r"(?i)rp\.?|idr|\s| ", "", str(v))
        neg = s.startswith("(") and s.endswith(")")
        s = s.strip("()")
        if s.endswith("-"):  # trailing minus, used by some bank exports
            neg, s = True, s[:-1]
        thousands = "." if decimal_sep == "," else ","
        s = s.replace(thousands, "").replace(decimal_sep, ".")
        if not re.fullmatch(r"[+-]?\d+(\.\d+)?", s):
            return None, "AMOUNT_INVALID"
        d = Decimal(s)
        if neg:
            d = -abs(d)
    try:
        if not d.is_finite():
            return None, "AMOUNT_INVALID"
        if d == 0:
            return None, "AMOUNT_ZERO"
        if d != d.quantize(Decimal("0.01")):
            return None, "AMOUNT_PRECISION"
        if abs(d) >= Decimal(10) ** 16:
            return None, "AMOUNT_INVALID"
    except InvalidOperation:
        return None, "AMOUNT_INVALID"
    return d.quantize(Decimal("0.01")), None


TYPE_WORDS = {
    "income": {"income", "pemasukan", "masuk", "in", "credit", "kredit", "cr", "k", "+"},
    "expense": {"expense", "pengeluaran", "keluar", "out", "debit", "debet", "db", "dr", "d", "-"},
    "transfer": {"transfer", "pindah"},
}


def parse_type(v) -> str | None:
    s = str(v).strip().lower() if not _blank(v) else ""
    return next((t for t, words in TYPE_WORDS.items() if s in words), None)


# --- row normalization ---

@dataclass
class Lookups:
    accounts: dict[str, str]  # lower(name) -> account id
    categories: dict[tuple[str, str], str]  # (type, lower(name)) -> category id
    default_account_id: str | None
    today: date


def normalize_row(raw: dict, m: dict, lk: Lookups) -> tuple[dict, list[str], list[str]]:
    """Map one source row to a canonical transaction payload. Returns (payload, errors, warnings).
    `m` is a validated ImportMapping dict."""
    errors: list[str] = []
    warnings: list[str] = []
    col = lambda key: raw.get(m[key]) if m.get(key) else None

    tx_date, err = parse_date(col("date_column"), m["date_format"])
    if err:
        errors.append(err)
    elif not EARLIEST_DATE <= tx_date <= lk.today + timedelta(days=366):
        errors.append("DATE_OUT_OF_RANGE")

    sep = m["decimal_separator"]
    tx_type = None
    amount = None
    if m.get("debit_column") or m.get("credit_column"):
        debit, credit = col("debit_column"), col("credit_column")
        if not _blank(debit) and not _blank(credit):
            errors.append("BOTH_DEBIT_CREDIT")
        elif not _blank(debit):
            amount, err = parse_amount(debit, sep)
            tx_type = "expense"
        else:
            amount, err = parse_amount(credit, sep)
            tx_type = "income"
        if not _blank(debit) or not _blank(credit):
            if err:
                errors.append(err)
        else:
            errors.append("AMOUNT_MISSING")
    else:
        amount, err = parse_amount(col("amount_column"), sep)
        if err:
            errors.append(err)
        if m.get("type_column"):
            tx_type = parse_type(col("type_column"))
            if tx_type is None:
                errors.append("TYPE_UNKNOWN")
        elif m["amount_sign"] == "signed" and amount is not None:
            tx_type = "expense" if amount < 0 else "income"
        else:
            tx_type = m["amount_sign"] if m["amount_sign"] != "signed" else None
    if tx_type == "transfer":
        errors.append("TRANSFER_NOT_SUPPORTED")

    account_id = lk.default_account_id
    if m.get("account_column") and not _blank(col("account_column")):
        account_id = lk.accounts.get(str(col("account_column")).strip().lower())
        if not account_id:
            errors.append("ACCOUNT_UNKNOWN")
    elif not account_id:
        errors.append("ACCOUNT_MISSING")

    category_id = None
    cat = col("category_column")
    if not _blank(cat) and tx_type in ("income", "expense"):
        category_id = lk.categories.get((tx_type, str(cat).strip().lower()))
        if not category_id:
            warnings.append("CATEGORY_UNMATCHED")

    desc = None if _blank(col("description_column")) else str(col("description_column")).strip()
    if desc and len(desc) > DESCRIPTION_MAX:
        desc = desc[:DESCRIPTION_MAX]
        warnings.append("DESCRIPTION_TRUNCATED")
    notes = None if _blank(col("notes_column")) else str(col("notes_column")).strip()[:2000]

    payload = {
        "transaction_date": tx_date.isoformat() if tx_date else None,
        "amount": str(abs(amount)) if amount is not None else None,
        "transaction_type": tx_type,
        "account_id": account_id,
        "category_id": category_id,
        "description": desc,
        "notes": notes,
    }
    return payload, errors, warnings


def fingerprint(p: dict, with_description: bool) -> str:
    """Duplicate key: account + date + type + amount (+ normalized description)."""
    desc = " ".join((p.get("description") or "").lower().split()) if with_description else ""
    key = "|".join([str(p["account_id"]), p["transaction_date"], p["transaction_type"],
                    str(Decimal(p["amount"]).quantize(Decimal("0.01"))), desc])
    return hashlib.sha256(key.encode()).hexdigest()
