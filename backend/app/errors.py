"""Stable error codes with localized messages (API.md section 1)."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

MESSAGES: dict[str, dict[str, str]] = {
    "CSRF_REJECTED": {
        "en": "The request was rejected. Please reload the page.",
        "id": "Permintaan ditolak. Silakan muat ulang halaman.",
    },
    "WRONG_PASSWORD": {
        "en": "The password is incorrect.",
        "id": "Kata sandi salah.",
    },
    "OWNS_SHARED_WORKSPACE": {
        "en": "You own a workspace that has other members. Remove them or delete it first.",
        "id": "Anda pemilik ruang kerja yang masih punya anggota lain. Keluarkan mereka atau hapus ruang kerjanya dulu.",
    },
    "INVALID_CREDENTIALS": {
        "en": "Email or password is incorrect.",
        "id": "Email atau kata sandi salah.",
    },
    "EMAIL_TAKEN": {
        "en": "This email cannot be used to register.",
        "id": "Email ini tidak dapat digunakan untuk mendaftar.",
    },
    "UNAUTHENTICATED": {"en": "Please sign in again.", "id": "Silakan masuk kembali."},
    "WORKSPACE_FORBIDDEN": {
        "en": "You do not have access to this workspace.",
        "id": "Anda tidak memiliki akses ke workspace ini.",
    },
    "ROLE_FORBIDDEN": {
        "en": "Your role does not allow this action.",
        "id": "Peran Anda tidak mengizinkan tindakan ini.",
    },
    "NOT_FOUND": {"en": "The resource was not found.", "id": "Data tidak ditemukan."},
    "USER_NOT_FOUND": {
        "en": "No registered user has this email.",
        "id": "Tidak ada pengguna terdaftar dengan email ini.",
    },
    "ALREADY_MEMBER": {
        "en": "This user is already in the workspace.",
        "id": "Pengguna ini sudah ada di workspace.",
    },
    "PERSONAL_WORKSPACE": {
        "en": "Personal workspaces cannot have other members.",
        "id": "Workspace pribadi tidak dapat memiliki anggota lain.",
    },
    "OWNER_PROTECTED": {
        "en": "The owner cannot be changed or removed here.",
        "id": "Pemilik tidak dapat diubah atau dihapus di sini.",
    },
    "NO_INVITATION": {"en": "No pending invitation.", "id": "Tidak ada undangan tertunda."},
    "INVALID_ACCOUNT": {
        "en": "Account is not valid for this workspace.",
        "id": "Akun tidak valid untuk workspace ini.",
    },
    "INVALID_CATEGORY": {
        "en": "Category is not valid for this transaction type.",
        "id": "Kategori tidak valid untuk jenis transaksi ini.",
    },
    "CURRENCY_MISMATCH": {
        "en": "Only the workspace currency is supported.",
        "id": "Hanya mata uang workspace yang didukung.",
    },
    "IN_USE": {
        "en": "This item is still used by other records.",
        "id": "Data ini masih digunakan oleh catatan lain.",
    },
    "DUPLICATE": {"en": "This item already exists.", "id": "Data ini sudah ada."},
    "UNSUPPORTED_FORMAT": {
        "en": "Only CSV and XLSX files are supported.",
        "id": "Hanya file CSV dan XLSX yang didukung.",
    },
    "FILE_SIGNATURE_MISMATCH": {
        "en": "The file content does not match its extension.",
        "id": "Isi file tidak sesuai dengan ekstensinya.",
    },
    "FILE_UNREADABLE": {
        "en": "The file could not be read. It may be damaged.",
        "id": "File tidak dapat dibaca. Mungkin file rusak.",
    },
    "FILE_HAS_MACROS": {
        "en": "Files with macros are not accepted.",
        "id": "File dengan makro tidak diterima.",
    },
    "FILE_TOO_LARGE": {
        "en": "The file is larger than 5 MB.",
        "id": "Ukuran file melebihi 5 MB.",
    },
    "FILE_EMPTY": {"en": "The file is empty.", "id": "File kosong."},
    "TOO_MANY_ROWS": {
        "en": "The file has more than 5,000 rows. Split it into smaller files.",
        "id": "File berisi lebih dari 5.000 baris. Pecah menjadi beberapa file.",
    },
    "TOO_MANY_SHEETS": {
        "en": "The workbook has more than 20 sheets.",
        "id": "Workbook berisi lebih dari 20 sheet.",
    },
    "SHEET_NOT_FOUND": {"en": "Sheet not found.", "id": "Sheet tidak ditemukan."},
    "HEADER_ROW_OUT_OF_RANGE": {
        "en": "The header row is beyond the end of the sheet.",
        "id": "Baris judul melewati akhir sheet.",
    },
    "COLUMN_NOT_FOUND": {
        "en": "A mapped column does not exist in the header row.",
        "id": "Kolom yang dipetakan tidak ada di baris judul.",
    },
    "IMPORT_STATE": {
        "en": "This import cannot do that in its current state.",
        "id": "Import ini tidak dapat melakukan itu pada status saat ini.",
    },
    "IDEMPOTENCY_KEY_REQUIRED": {
        "en": "An Idempotency-Key header is required.",
        "id": "Header Idempotency-Key wajib diisi.",
    },
    "STALE_PREVIEW": {
        "en": "Accounts or categories changed since the preview. Run the preview again.",
        "id": "Akun atau kategori berubah sejak pratinjau. Jalankan pratinjau lagi.",
    },
    "EXPORT_TOO_LARGE": {
        "en": "Too many transactions for one export. Choose a shorter date range.",
        "id": "Terlalu banyak transaksi untuk satu export. Pilih rentang tanggal yang lebih pendek.",
    },
    "RATE_LIMITED": {
        "en": "Too many attempts. Please wait a minute and try again.",
        "id": "Terlalu banyak percobaan. Tunggu sebentar lalu coba lagi.",
    },
    "VALIDATION_ERROR": {
        "en": "Some fields are invalid.",
        "id": "Beberapa isian tidak valid.",
    },
}


class AppError(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code


def _lang(request: Request) -> str:
    return "en" if request.headers.get("accept-language", "").lower().startswith("en") else "id"


def _body(request: Request, code: str, **extra) -> dict:
    msg = MESSAGES.get(code, {}).get(_lang(request), code)
    rid = getattr(request.state, "request_id", None)
    return {"error": {"code": code, "message": msg, "request_id": rid, **extra}}


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(_body(request, exc.code), status_code=exc.status)


async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Field paths and messages only; never echo the submitted input back (it may be sensitive).
    fields = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse(_body(request, "VALIDATION_ERROR", fields=fields), status_code=422)
