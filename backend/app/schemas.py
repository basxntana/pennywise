"""Typed request/response schemas. Money is Decimal, which Pydantic serializes as a string."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Money = Annotated[Decimal, Field(max_digits=18, decimal_places=2)]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]
Name = Annotated[str, Field(min_length=1, max_length=120)]
Lang = Literal["id", "en"]
Role = Literal["owner", "admin", "member", "viewer"]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- auth / users ---
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(None, max_length=120)
    preferred_language: Lang = "id"

    @field_validator("email")
    @classmethod
    def lower(cls, v: str) -> str:
        return v.lower()


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(Out):
    id: uuid.UUID
    email: str
    display_name: str | None
    preferred_language: Lang


class UserPatch(BaseModel):
    display_name: str | None = Field(None, max_length=120)
    preferred_language: Lang | None = None


# --- workspaces ---
class WorkspaceIn(BaseModel):
    name: Name
    workspace_type: Literal["personal", "household"]
    currency_code: Currency = "IDR"
    timezone: str = "Asia/Jakarta"


class WorkspacePatch(BaseModel):
    name: Name | None = None
    timezone: str | None = None


class WorkspaceOut(Out):
    id: uuid.UUID
    name: str
    workspace_type: str
    currency_code: str
    timezone: str
    role: Role | None = None
    status: str | None = None


class InviteIn(BaseModel):
    email: EmailStr
    role: Literal["admin", "member", "viewer"] = "member"


class MemberPatch(BaseModel):
    role: Literal["admin", "member", "viewer"] | None = None
    status: Literal["active", "suspended"] | None = None


class MemberOut(Out):
    id: uuid.UUID
    user_id: uuid.UUID
    email: str
    display_name: str | None
    role: Role
    status: str


# --- accounts / categories ---
class AccountIn(BaseModel):
    name: Name
    account_type: Literal["cash", "bank", "ewallet", "other"]
    opening_balance: Money = Decimal(0)


class AccountPatch(BaseModel):
    name: Name | None = None
    account_type: Literal["cash", "bank", "ewallet", "other"] | None = None
    opening_balance: Money | None = None
    is_active: bool | None = None


class AccountOut(Out):
    id: uuid.UUID
    name: str
    account_type: str
    opening_balance: Decimal
    currency_code: str
    is_active: bool
    balance: Decimal | None = None


class CategoryIn(BaseModel):
    name: Name
    transaction_type: Literal["income", "expense"]


class CategoryPatch(BaseModel):
    name: Name


class CategoryOut(Out):
    id: uuid.UUID
    name: str
    transaction_type: str
    is_system: bool
    system_key: str | None


# --- transactions ---
TxType = Literal["income", "expense", "transfer"]


class TransactionIn(BaseModel):
    account_id: uuid.UUID
    to_account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    transaction_type: TxType
    amount: PositiveMoney
    currency_code: Currency = "IDR"
    transaction_date: date
    description: str | None = Field(None, max_length=255)
    notes: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def shape(self):
        if self.transaction_type == "transfer":
            if not self.to_account_id or self.to_account_id == self.account_id:
                raise ValueError("transfer requires a different to_account_id")
            if self.category_id:
                raise ValueError("transfers have no category")
        elif self.to_account_id:
            raise ValueError("to_account_id is only for transfers")
        return self


class TransactionOut(Out):
    id: uuid.UUID
    workspace_id: uuid.UUID
    account_id: uuid.UUID
    to_account_id: uuid.UUID | None
    category_id: uuid.UUID | None
    transaction_type: str
    amount: Decimal
    currency_code: str
    transaction_date: date
    description: str | None
    notes: str | None
    source: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    limit: int


# --- budgets / goals ---
class BudgetIn(BaseModel):
    category_id: uuid.UUID | None = None
    month: Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]  # YYYY-MM
    amount: Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2)]
    alert_threshold_pct: int = Field(80, ge=1, le=200)


class BudgetPatch(BaseModel):
    amount: Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2)] | None = None
    alert_threshold_pct: int | None = Field(None, ge=1, le=200)


class BudgetOut(Out):
    id: uuid.UUID
    category_id: uuid.UUID | None
    period_start: date
    period_end: date
    amount: Decimal
    currency_code: str
    alert_threshold_pct: int


class GoalIn(BaseModel):
    name: Name
    target_amount: PositiveMoney
    target_date: date | None = None
    account_id: uuid.UUID | None = None


class GoalPatch(BaseModel):
    name: Name | None = None
    target_amount: PositiveMoney | None = None
    target_date: date | None = None
    status: Literal["active", "paused", "cancelled", "completed"] | None = None


class GoalOut(Out):
    id: uuid.UUID
    name: str
    target_amount: Decimal
    current_allocated_amount: Decimal
    currency_code: str
    target_date: date | None
    account_id: uuid.UUID | None
    status: str
    progress_pct: Decimal | None = None
    required_monthly_contribution: Decimal | None = None


class ContributionIn(BaseModel):
    amount: PositiveMoney
    contribution_date: date
    account_id: uuid.UUID | None = None
    note: str | None = Field(None, max_length=255)


class ContributionOut(Out):
    id: uuid.UUID
    amount: Decimal
    contribution_date: date
    account_id: uuid.UUID | None
    note: str | None
    created_by: uuid.UUID


# --- imports ---
class ImportMapping(BaseModel):
    """How source columns map to canonical transaction fields (DATA_DICTIONARY.md section 6)."""

    sheet: str | None = None  # XLSX only; CSV has a single implicit sheet
    header_row: int = Field(1, ge=1, le=50)
    date_column: str
    amount_column: str | None = None
    debit_column: str | None = None
    credit_column: str | None = None
    type_column: str | None = None
    description_column: str | None = None
    category_column: str | None = None
    account_column: str | None = None
    notes_column: str | None = None
    default_account_id: uuid.UUID | None = None
    date_format: Literal["auto", "DMY", "MDY", "YMD"] = "auto"
    decimal_separator: Literal[".", ","] = "."
    # Without a type column: "signed" = negative is expense, positive is income;
    # "expense"/"income" = every row is that type.
    amount_sign: Literal["signed", "expense", "income"] = "signed"
    match_description_for_duplicates: bool = True

    @model_validator(mode="after")
    def check(self):
        has_dc = bool(self.debit_column or self.credit_column)
        if bool(self.amount_column) == has_dc:
            raise ValueError("map either amount_column or debit/credit columns")
        if has_dc and self.type_column:
            raise ValueError("type_column is not used with debit/credit columns")
        if not self.account_column and not self.default_account_id:
            raise ValueError("map account_column or choose default_account_id")
        return self


class ImportJobOut(Out):
    id: uuid.UUID
    filename: str
    file_type: str
    status: str
    sheets: list[str] | None
    mapping: dict | None
    total_rows: int
    ready_rows: int
    invalid_rows: int
    duplicate_rows: int
    committed_rows: int
    created_at: datetime
    committed_at: datetime | None
    previously_imported: bool = False
    columns: list[str] | None = None
    sample_rows: list[list[str | None]] | None = None


class ImportRowOut(Out):
    row_number: int
    status: str
    payload: dict
    errors: list[str]
    warnings: list[str]
    duplicate_of: str | None


class ImportCommitIn(BaseModel):
    confirm: Literal[True]
    # Possible duplicates are skipped unless the user explicitly includes them.
    include_duplicate_rows: list[int] = Field(default_factory=list, max_length=5000)


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=128)
