"""Monthly budgets and savings goals with explicit contributions."""

import calendar
import uuid
from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import select, update

from app.deps import Viewer, Writer
from app.errors import AppError
from app.models import Budget, Category, GoalContribution, SavingsGoal
from app.routers.ledger import _commit, _get
from app.schemas import (
    BudgetIn,
    BudgetOut,
    BudgetPatch,
    ContributionIn,
    ContributionOut,
    GoalIn,
    GoalOut,
    GoalPatch,
)
from app.services import account_belongs, goal_view

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["planning"])


def month_bounds(month: str) -> tuple[date, date]:
    y, m = map(int, month.split("-"))
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


# --- budgets ---
@router.get("/budgets", response_model=list[BudgetOut])
def list_budgets(ctx: Viewer, month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$")):
    stmt = select(Budget).where(Budget.workspace_id == ctx.workspace.id)
    if month:
        stmt = stmt.where(Budget.period_start == month_bounds(month)[0])
    return ctx.db.scalars(stmt.order_by(Budget.period_start.desc())).all()


@router.post("/budgets", response_model=BudgetOut, status_code=201)
def create_budget(body: BudgetIn, ctx: Writer):
    if body.category_id and not ctx.db.scalar(
        select(Category.id).where(
            Category.id == body.category_id,
            Category.workspace_id == ctx.workspace.id,
            Category.transaction_type == "expense",
        )
    ):
        raise AppError(422, "INVALID_CATEGORY")
    start, end = month_bounds(body.month)
    b = Budget(
        workspace_id=ctx.workspace.id, category_id=body.category_id, period_start=start,
        period_end=end, amount=body.amount, currency_code=ctx.workspace.currency_code,
        alert_threshold_pct=body.alert_threshold_pct,
    )
    ctx.db.add(b)
    _commit(ctx, "DUPLICATE")
    return b


@router.patch("/budgets/{budget_id}", response_model=BudgetOut)
def update_budget(budget_id: uuid.UUID, body: BudgetPatch, ctx: Writer):
    b = _get(ctx, Budget, budget_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(b, k, v)
    ctx.db.commit()
    return b


@router.delete("/budgets/{budget_id}", status_code=204)
def delete_budget(budget_id: uuid.UUID, ctx: Writer):
    ctx.db.delete(_get(ctx, Budget, budget_id))
    ctx.db.commit()


# --- goals ---
def _goal_out(g: SavingsGoal) -> GoalOut:
    return GoalOut.model_validate(g).model_copy(update=goal_view(g, date.today()))


@router.get("/goals", response_model=list[GoalOut])
def list_goals(ctx: Viewer):
    goals = ctx.db.scalars(
        select(SavingsGoal).where(SavingsGoal.workspace_id == ctx.workspace.id)
        .order_by(SavingsGoal.created_at)
    )
    return [_goal_out(g) for g in goals]


@router.post("/goals", response_model=GoalOut, status_code=201)
def create_goal(body: GoalIn, ctx: Writer):
    if body.account_id and not account_belongs(ctx.db, ctx.workspace.id, body.account_id):
        raise AppError(422, "INVALID_ACCOUNT")
    g = SavingsGoal(workspace_id=ctx.workspace.id, currency_code=ctx.workspace.currency_code,
                    **body.model_dump())
    ctx.db.add(g)
    ctx.db.commit()
    return _goal_out(g)


@router.patch("/goals/{goal_id}", response_model=GoalOut)
def update_goal(goal_id: uuid.UUID, body: GoalPatch, ctx: Writer):
    g = _get(ctx, SavingsGoal, goal_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None or k == "target_date":  # target_date may be cleared
            setattr(g, k, v)
    ctx.db.commit()
    return _goal_out(g)


@router.delete("/goals/{goal_id}", status_code=204)
def delete_goal(goal_id: uuid.UUID, ctx: Writer):
    ctx.db.delete(_get(ctx, SavingsGoal, goal_id))
    ctx.db.commit()


@router.get("/goals/{goal_id}/contributions", response_model=list[ContributionOut])
def list_contributions(goal_id: uuid.UUID, ctx: Viewer):
    _get(ctx, SavingsGoal, goal_id)
    return ctx.db.scalars(
        select(GoalContribution)
        .where(GoalContribution.goal_id == goal_id, GoalContribution.workspace_id == ctx.workspace.id)
        .order_by(GoalContribution.contribution_date.desc())
    ).all()


@router.post("/goals/{goal_id}/contributions", response_model=GoalOut, status_code=201)
def add_contribution(goal_id: uuid.UUID, body: ContributionIn, ctx: Writer):
    g = _get(ctx, SavingsGoal, goal_id)
    if body.account_id and not account_belongs(ctx.db, ctx.workspace.id, body.account_id):
        raise AppError(422, "INVALID_ACCOUNT")
    ctx.db.add(GoalContribution(goal_id=g.id, workspace_id=ctx.workspace.id,
                                created_by=ctx.user.id, **body.model_dump()))
    # Atomic increment so concurrent contributions are not lost.
    ctx.db.execute(
        update(SavingsGoal).where(SavingsGoal.id == g.id)
        .values(current_allocated_amount=SavingsGoal.current_allocated_amount + body.amount)
    )
    ctx.db.flush()
    ctx.db.refresh(g)
    if g.status == "active" and g.current_allocated_amount >= g.target_amount:
        g.status = "completed"
    ctx.db.commit()
    return _goal_out(g)
