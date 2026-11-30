"""CSV/XLSX import: upload -> mapping -> preview -> explicit commit (API.md section 5).

Nothing reaches `transactions` before commit. Commit requires `confirm: true` and an
Idempotency-Key header; repeating a commit returns the first result instead of inserting again.
The uploaded bytes are dropped on commit/cancel, and lazily after 24 hours.
"""

import hashlib
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, File, Header, Query, Request, UploadFile
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from app import importer
from app.deps import Ctx, Viewer, Writer, audit
from app.errors import AppError
from app.importer import ImportFileError
from app.models import Account, Category, ImportJob, ImportRow, Transaction
from app.schemas import ImportCommitIn, ImportJobOut, ImportMapping, ImportRowOut, Page

router = APIRouter(prefix="/workspaces/{workspace_id}/imports", tags=["imports"])

RETENTION = timedelta(hours=24)
OPEN = ("uploaded", "mapped", "previewed")
SAMPLE_ROWS = 8


def _job(ctx: Ctx, job_id: uuid.UUID, lock: bool = False) -> ImportJob:
    stmt = select(ImportJob).where(ImportJob.id == job_id, ImportJob.workspace_id == ctx.workspace.id)
    job = ctx.db.scalar(stmt.with_for_update() if lock else stmt)
    if not job:
        raise AppError(404, "NOT_FOUND")
    return job


def _file_error(e: ImportFileError) -> AppError:
    return AppError(e.status, e.code)


def _expire_old(ctx: Ctx) -> None:
    """Retention: drop file bytes and staged rows of abandoned imports."""
    cutoff = datetime.now(UTC) - RETENTION
    old = select(ImportJob.id).where(ImportJob.status.in_(OPEN), ImportJob.created_at < cutoff)
    ctx.db.execute(delete(ImportRow).where(ImportRow.job_id.in_(old)))
    ctx.db.execute(
        update(ImportJob)
        .where(ImportJob.status.in_(OPEN), ImportJob.created_at < cutoff)
        .values(status="expired", file_data=None)
    )


def _grid(job: ImportJob, sheet: str | None, max_rows: int) -> list[list]:
    if job.file_data is None:
        raise AppError(409, "IMPORT_STATE")
    try:
        return importer.read_grid(job.file_data, job.file_type, sheet, max_rows)
    except ImportFileError as e:
        raise _file_error(e) from None


def _cell(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, datetime) and v.time() == datetime.min.time():
        return v.date().isoformat()
    return str(v)[:200]


def _out(job: ImportJob, **extra) -> ImportJobOut:
    return ImportJobOut.model_validate(job).model_copy(update=extra)


@router.get("", response_model=list[ImportJobOut])
def history(ctx: Viewer):
    return ctx.db.scalars(
        select(ImportJob).where(ImportJob.workspace_id == ctx.workspace.id)
        .order_by(ImportJob.created_at.desc()).limit(50)
    ).all()


@router.post("", response_model=ImportJobOut, status_code=201)
async def upload(ctx: Writer, request: Request, file: Annotated[UploadFile, File()]):
    data = await file.read(importer.MAX_BYTES + 1)
    if len(data) > importer.MAX_BYTES:
        raise AppError(413, "FILE_TOO_LARGE")
    if not data.strip():
        raise AppError(422, "FILE_EMPTY")
    name = importer.sanitize_filename(file.filename)
    try:
        file_type = importer.detect_type(name, data)
        sheets = importer.sheet_names(data, file_type)
    except ImportFileError as e:
        raise _file_error(e) from None
    _expire_old(ctx)
    digest = hashlib.sha256(data).hexdigest()
    seen = ctx.db.scalar(
        select(func.count()).select_from(ImportJob).where(
            ImportJob.workspace_id == ctx.workspace.id, ImportJob.file_hash == digest,
            ImportJob.status == "committed",
        )
    )
    job = ImportJob(
        workspace_id=ctx.workspace.id, uploaded_by=ctx.user.id, filename=name,
        file_type=file_type, file_hash=digest, file_data=data, sheets=sheets, status="uploaded",
    )
    ctx.db.add(job)
    audit(ctx.db, request, "import.upload", ctx.user.id, ctx.workspace.id, str(job.id),
          {"file_type": file_type, "bytes": len(data)})
    ctx.db.commit()
    return _out(job, previously_imported=bool(seen))


@router.get("/{job_id}", response_model=ImportJobOut)
def status(
    job_id: uuid.UUID,
    ctx: Viewer,
    sheet: str | None = None,
    header_row: Annotated[int | None, Query(ge=1, le=50)] = None,
):
    """Job status. While the file is still held, also returns the header columns and the
    first rows of the chosen sheet/header row so the user can map columns."""
    job = _job(ctx, job_id)
    if job.status not in OPEN:
        return _out(job)
    saved = job.mapping or {}
    sheet = sheet or saved.get("sheet") or job.sheets[0]
    header_row = header_row or saved.get("header_row") or 1
    grid = _grid(job, sheet, header_row + SAMPLE_ROWS)
    try:
        columns, rows = importer.headers_and_rows(grid, header_row)
    except ImportFileError as e:
        raise _file_error(e) from None
    sample = [[_cell(r[c]) for c in columns] for _, r in rows[:SAMPLE_ROWS]]
    return _out(job, columns=columns, sample_rows=sample)


def _read_rows(job: ImportJob, m: ImportMapping) -> tuple[list[str], list[tuple[int, dict]]]:
    sheet = m.sheet if job.file_type == "xlsx" else importer.CSV_SHEET
    if job.file_type == "xlsx" and sheet not in (job.sheets or []):
        raise AppError(422, "SHEET_NOT_FOUND")
    grid = _grid(job, sheet, m.header_row + importer.MAX_ROWS + 1)
    try:
        return importer.headers_and_rows(grid, m.header_row)
    except ImportFileError as e:
        raise _file_error(e) from None


@router.post("/{job_id}/mapping", response_model=ImportJobOut)
def save_mapping(job_id: uuid.UUID, body: ImportMapping, ctx: Writer):
    job = _job(ctx, job_id, lock=True)
    if job.status not in OPEN:
        raise AppError(409, "IMPORT_STATE")
    if job.file_type == "xlsx" and not body.sheet:
        body.sheet = job.sheets[0]
    columns, _ = _read_rows(job, body)
    mapped = [v for k, v in body.model_dump().items() if k.endswith("_column") and v]
    if any(c not in columns for c in mapped):
        raise AppError(422, "COLUMN_NOT_FOUND")
    if body.default_account_id and not ctx.db.scalar(
        select(Account.id).where(Account.id == body.default_account_id,
                                 Account.workspace_id == ctx.workspace.id)
    ):
        raise AppError(422, "INVALID_ACCOUNT")
    job.mapping = body.model_dump(mode="json")
    job.status = "mapped"
    ctx.db.query(ImportRow).filter(ImportRow.job_id == job.id).delete()
    job.total_rows = job.ready_rows = job.invalid_rows = job.duplicate_rows = 0
    ctx.db.commit()
    return _out(job, columns=columns)


@router.post("/{job_id}/preview", response_model=ImportJobOut)
def preview(job_id: uuid.UUID, ctx: Writer):
    """Normalize and validate every row, then flag possible duplicates (within the file and
    against existing transactions). Stages rows; writes no transactions."""
    job = _job(ctx, job_id, lock=True)
    if job.status not in ("mapped", "previewed") or not job.mapping:
        raise AppError(409, "IMPORT_STATE")
    m = ImportMapping.model_validate(job.mapping)
    _, rows = _read_rows(job, m)
    ws = ctx.workspace.id
    lookups = importer.Lookups(
        accounts={
            n.lower(): str(i)
            for i, n in ctx.db.execute(select(Account.id, Account.name).where(Account.workspace_id == ws))
        },
        categories={
            (t, n.lower()): str(i)
            for i, n, t in ctx.db.execute(
                select(Category.id, Category.name, Category.transaction_type)
                .where(Category.workspace_id == ws)
            )
        },
        default_account_id=str(m.default_account_id) if m.default_account_id else None,
        today=date.today(),
    )
    staged = []
    for row_number, raw in rows:
        payload, errors, warnings = importer.normalize_row(raw, job.mapping, lookups)
        staged.append(ImportRow(job_id=job.id, row_number=row_number, payload=payload,
                                errors=errors, warnings=warnings,
                                status="invalid" if errors else "ready"))

    # Duplicate detection: fingerprints of valid rows vs. each other and vs. the ledger.
    with_desc = m.match_description_for_duplicates
    valid = [r for r in staged if r.status == "ready"]
    existing: dict[str, str] = {}
    if valid:
        dates = [date.fromisoformat(r.payload["transaction_date"]) for r in valid]
        t = Transaction
        for tx in ctx.db.execute(
            select(t.id, t.account_id, t.transaction_date, t.transaction_type, t.amount,
                   t.description)
            .where(t.workspace_id == ws, t.transaction_date.between(min(dates), max(dates)),
                   t.transaction_type != "transfer")
        ):
            fp = importer.fingerprint(
                {"account_id": str(tx.account_id), "transaction_date": tx.transaction_date.isoformat(),
                 "transaction_type": tx.transaction_type, "amount": str(tx.amount),
                 "description": tx.description},
                with_desc,
            )
            existing.setdefault(fp, f"tx:{tx.id}")
    first_in_file: dict[str, int] = {}
    for r in valid:
        r.fingerprint = importer.fingerprint(r.payload, with_desc)
        dup = existing.get(r.fingerprint) or (
            f"row:{first_in_file[r.fingerprint]}" if r.fingerprint in first_in_file else None
        )
        first_in_file.setdefault(r.fingerprint, r.row_number)
        if dup:
            r.status, r.duplicate_of = "duplicate", dup

    ctx.db.query(ImportRow).filter(ImportRow.job_id == job.id).delete()
    ctx.db.add_all(staged)
    job.status = "previewed"
    job.total_rows = len(staged)
    job.ready_rows = sum(r.status == "ready" for r in staged)
    job.invalid_rows = sum(r.status == "invalid" for r in staged)
    job.duplicate_rows = sum(r.status == "duplicate" for r in staged)
    ctx.db.commit()
    return _out(job)


def _rows(ctx: Ctx, job_id: uuid.UUID, status: str | None, page: int, limit: int):
    _job(ctx, job_id)
    conds = [ImportRow.job_id == job_id] + ([ImportRow.status == status] if status else [])
    total = ctx.db.scalar(select(func.count()).select_from(ImportRow).where(*conds))
    items = ctx.db.scalars(
        select(ImportRow).where(*conds).order_by(ImportRow.row_number)
        .offset((page - 1) * limit).limit(limit)
    ).all()
    return Page[ImportRowOut](items=items, total=total, page=page, limit=limit)


Pg = Annotated[int, Query(ge=1)]
Lim = Annotated[int, Query(ge=1, le=500)]


@router.get("/{job_id}/rows", response_model=Page[ImportRowOut])
def rows(job_id: uuid.UUID, ctx: Viewer,
         status: Literal["ready", "invalid", "duplicate"] | None = None,
         page: Pg = 1, limit: Lim = 100):
    return _rows(ctx, job_id, status, page, limit)


@router.get("/{job_id}/errors", response_model=Page[ImportRowOut])
def errors(job_id: uuid.UUID, ctx: Viewer, page: Pg = 1, limit: Lim = 100):
    return _rows(ctx, job_id, "invalid", page, limit)


@router.post("/{job_id}/commit", response_model=ImportJobOut)
def commit(
    job_id: uuid.UUID,
    body: ImportCommitIn,
    ctx: Writer,
    request: Request,
    idempotency_key: Annotated[str | None, Header(max_length=100)] = None,
):
    if not idempotency_key:
        raise AppError(400, "IDEMPOTENCY_KEY_REQUIRED")
    job = _job(ctx, job_id, lock=True)  # row lock serializes concurrent commits
    if job.status == "committed":
        if job.idempotency_key == idempotency_key:
            return _out(job)
        raise AppError(409, "IMPORT_STATE")
    if job.status != "previewed":
        raise AppError(409, "IMPORT_STATE")
    include = set(body.include_duplicate_rows)
    staged = ctx.db.scalars(
        select(ImportRow).where(ImportRow.job_id == job.id, ImportRow.status != "invalid")
        .order_by(ImportRow.row_number)
    ).all()
    chosen = [r for r in staged if r.status == "ready" or r.row_number in include]
    for r in chosen:
        p = r.payload
        ctx.db.add(Transaction(
            workspace_id=ctx.workspace.id, account_id=uuid.UUID(p["account_id"]),
            category_id=uuid.UUID(p["category_id"]) if p["category_id"] else None,
            transaction_type=p["transaction_type"], amount=p["amount"],
            currency_code=ctx.workspace.currency_code,
            transaction_date=date.fromisoformat(p["transaction_date"]),
            description=p["description"], notes=p["notes"], source="import",
            import_job_id=job.id, external_fingerprint=r.fingerprint, created_by=ctx.user.id,
        ))
    job.status, job.committed_rows = "committed", len(chosen)
    job.idempotency_key, job.committed_at = idempotency_key, datetime.now(UTC)
    job.file_data = None
    ctx.db.execute(delete(ImportRow).where(ImportRow.job_id == job.id))
    audit(ctx.db, request, "import.commit", ctx.user.id, ctx.workspace.id, str(job.id),
          {"committed": len(chosen), "skipped_duplicates": job.duplicate_rows - len(include & {
              r.row_number for r in staged if r.status == "duplicate"}),
           "invalid": job.invalid_rows})
    try:
        ctx.db.commit()
    except IntegrityError:
        ctx.db.rollback()
        raise AppError(409, "STALE_PREVIEW") from None
    return _out(job)


@router.delete("/{job_id}", status_code=204)
def cancel(job_id: uuid.UUID, ctx: Writer):
    job = _job(ctx, job_id, lock=True)
    if job.status not in OPEN:
        raise AppError(409, "IMPORT_STATE")
    ctx.db.execute(delete(ImportRow).where(ImportRow.job_id == job.id))
    job.status, job.file_data = "cancelled", None
    ctx.db.commit()
