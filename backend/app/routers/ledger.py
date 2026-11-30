"""Accounts, categories and transactions: the workspace ledger."""

import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.deps import Ctx, Viewer, Writer
from app.errors import AppError
from app.models import Account, Category, Transaction
from app.schemas import (
    AccountIn,
    AccountOut,
    AccountPatch,
    CategoryIn,
    CategoryOut,
    CategoryPatch,
    Page,
    TransactionIn,
    TransactionOut,
)
from app.services import account_balances, account_belongs, category_belongs

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["ledger"])


def _get[T](ctx: Ctx, model: type[T], obj_id: uuid.UUID) -> T:
    obj = ctx.db.scalar(select(model).where(model.id == obj_id, model.workspace_id == ctx.workspace.id))
    if not obj:
        raise AppError(404, "NOT_FOUND")
    return obj


def _commit(ctx: Ctx, conflict_code: str) -> None:
    try:
        ctx.db.commit()
    except IntegrityError:
        ctx.db.rollback()
        raise AppError(409, conflict_code) from None


# --- accounts ---
@router.get("/accounts", response_model=list[AccountOut])
def list_accounts(ctx: Viewer):
    balances = account_balances(ctx.db, ctx.workspace.id)
    accounts = ctx.db.scalars(
        select(Account).where(Account.workspace_id == ctx.workspace.id).order_by(Account.created_at)
    )
    return [AccountOut.model_validate(a).model_copy(update={"balance": balances[a.id]}) for a in accounts]


@router.post("/accounts", response_model=AccountOut, status_code=201)
def create_account(body: AccountIn, ctx: Writer):
    a = Account(workspace_id=ctx.workspace.id, currency_code=ctx.workspace.currency_code, **body.model_dump())
    ctx.db.add(a)
    ctx.db.commit()
    return AccountOut.model_validate(a).model_copy(update={"balance": a.opening_balance})


@router.get("/accounts/{account_id}", response_model=AccountOut)
def get_account(account_id: uuid.UUID, ctx: Viewer):
    a = _get(ctx, Account, account_id)
    return AccountOut.model_validate(a).model_copy(
        update={"balance": account_balances(ctx.db, ctx.workspace.id)[a.id]}
    )


@router.patch("/accounts/{account_id}", response_model=AccountOut)
def update_account(account_id: uuid.UUID, body: AccountPatch, ctx: Writer):
    a = _get(ctx, Account, account_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(a, k, v)
    ctx.db.commit()
    return get_account(account_id, ctx)


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(account_id: uuid.UUID, ctx: Writer):
    """Accounts with transactions cannot be deleted (409); deactivate them instead."""
    ctx.db.delete(_get(ctx, Account, account_id))
    _commit(ctx, "IN_USE")


# --- categories ---
@router.get("/categories", response_model=list[CategoryOut])
def list_categories(ctx: Viewer):
    return ctx.db.scalars(
        select(Category)
        .where(Category.workspace_id == ctx.workspace.id)
        .order_by(Category.transaction_type, Category.is_system.desc(), Category.name)
    ).all()


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(body: CategoryIn, ctx: Writer):
    c = Category(workspace_id=ctx.workspace.id, **body.model_dump())
    ctx.db.add(c)
    _commit(ctx, "DUPLICATE")
    return c


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def rename_category(category_id: uuid.UUID, body: CategoryPatch, ctx: Writer):
    c = _get(ctx, Category, category_id)
    c.name, c.system_key = body.name, None  # renamed defaults show the user's own name
    _commit(ctx, "DUPLICATE")
    return c


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: uuid.UUID, ctx: Writer):
    ctx.db.delete(_get(ctx, Category, category_id))
    _commit(ctx, "IN_USE")


# --- transactions ---
def _validate_refs(ctx: Ctx, body: TransactionIn) -> None:
    if body.currency_code != ctx.workspace.currency_code:
        raise AppError(422, "CURRENCY_MISMATCH")
    for acc in filter(None, [body.account_id, body.to_account_id]):
        if not account_belongs(ctx.db, ctx.workspace.id, acc):
            raise AppError(422, "INVALID_ACCOUNT")
    if body.category_id and not category_belongs(
        ctx.db, ctx.workspace.id, body.category_id, body.transaction_type
    ):
        raise AppError(422, "INVALID_CATEGORY")


@router.get("/transactions", response_model=Page[TransactionOut])
def list_transactions(
    ctx: Viewer,
    q: Annotated[str | None, Query(max_length=100)] = None,
    transaction_type: Literal["income", "expense", "transfer"] | None = None,
    account_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    t = Transaction
    conds = [t.workspace_id == ctx.workspace.id]
    if q:
        like = f"%{q.replace('%', r'\%').replace('_', r'\_')}%"
        conds.append(or_(t.description.ilike(like), t.notes.ilike(like)))
    if transaction_type:
        conds.append(t.transaction_type == transaction_type)
    if account_id:
        conds.append(or_(t.account_id == account_id, t.to_account_id == account_id))
    if category_id:
        conds.append(t.category_id == category_id)
    if date_from:
        conds.append(t.transaction_date >= date_from)
    if date_to:
        conds.append(t.transaction_date <= date_to)
    total = ctx.db.scalar(select(func.count()).select_from(t).where(*conds))
    items = ctx.db.scalars(
        select(t)
        .where(*conds)
        .order_by(t.transaction_date.desc(), t.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()
    return Page[TransactionOut](items=items, total=total, page=page, limit=limit)


@router.post("/transactions", response_model=TransactionOut, status_code=201)
def create_transaction(body: TransactionIn, ctx: Writer):
    _validate_refs(ctx, body)
    tx = Transaction(workspace_id=ctx.workspace.id, created_by=ctx.user.id, source="manual",
                     **body.model_dump())
    ctx.db.add(tx)
    ctx.db.commit()
    ctx.db.refresh(tx)  # return DB-normalized values (e.g. amount scale)
    return tx


@router.get("/transactions/{transaction_id}", response_model=TransactionOut)
def get_transaction(transaction_id: uuid.UUID, ctx: Viewer):
    return _get(ctx, Transaction, transaction_id)


@router.patch("/transactions/{transaction_id}", response_model=TransactionOut)
def update_transaction(transaction_id: uuid.UUID, body: TransactionIn, ctx: Writer):
    """Full replacement of the editable fields (the form always sends the whole record)."""
    tx = _get(ctx, Transaction, transaction_id)
    _validate_refs(ctx, body)
    for k, v in body.model_dump().items():
        setattr(tx, k, v)
    ctx.db.commit()
    ctx.db.refresh(tx)
    return tx


@router.delete("/transactions/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: uuid.UUID, ctx: Writer):
    ctx.db.delete(_get(ctx, Transaction, transaction_id))
    ctx.db.commit()
