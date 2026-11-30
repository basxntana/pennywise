"""Workspaces and membership.

Role policy: owner/admin manage members; nobody can change or remove the owner through
these endpoints (ownership transfer is a separate, not-yet-built workflow); admins cannot
grant admin (only the owner can). Personal workspaces have exactly one member.
Invitation flow: owner/admin invites a registered email -> status 'invited' ->
the invitee accepts or declines.
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.deps import DB, Admin, CurrentUser, Owner, Viewer, audit, rate_limit
from app.errors import AppError
from app.models import User, Workspace, WorkspaceMember
from app.schemas import InviteIn, MemberOut, MemberPatch, WorkspaceIn, WorkspaceOut, WorkspacePatch
from app.services import create_workspace

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def _out(ws: Workspace, m: WorkspaceMember) -> WorkspaceOut:
    return WorkspaceOut.model_validate(ws).model_copy(update={"role": m.role, "status": m.status})


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(user: CurrentUser, db: DB):
    """Active workspaces plus pending invitations (status='invited')."""
    rows = db.execute(
        select(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user.id, WorkspaceMember.status != "suspended")
        .order_by(Workspace.created_at)
    ).all()
    return [_out(ws, m) for ws, m in rows]


@router.post("", response_model=WorkspaceOut, status_code=201)
def create(body: WorkspaceIn, user: CurrentUser, db: DB, request: Request):
    ws = create_workspace(
        db, user.id, body.name, body.workspace_type, body.currency_code, body.timezone
    )
    audit(db, request, "workspace.create", user.id, ws.id)
    db.commit()
    return WorkspaceOut.model_validate(ws).model_copy(update={"role": "owner", "status": "active"})


@router.get("/{workspace_id}", response_model=WorkspaceOut)
def detail(ctx: Viewer):
    return _out(ctx.workspace, ctx.membership)


@router.patch("/{workspace_id}", response_model=WorkspaceOut)
def update(body: WorkspacePatch, ctx: Admin):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(ctx.workspace, k, v)
    ctx.db.commit()
    return _out(ctx.workspace, ctx.membership)


@router.delete("/{workspace_id}", status_code=204)
def delete(ctx: Owner, request: Request):
    audit(ctx.db, request, "workspace.delete", ctx.user.id, None, str(ctx.workspace.id))
    ctx.db.delete(ctx.workspace)
    ctx.db.commit()


@router.get("/{workspace_id}/members", response_model=list[MemberOut])
def members(ctx: Viewer):
    rows = ctx.db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == ctx.workspace.id)
        .order_by(WorkspaceMember.joined_at.nulls_last())
    ).all()
    return [
        MemberOut(
            id=m.id, user_id=u.id, email=u.email, display_name=u.display_name, role=m.role,
            status=m.status,
        )
        for m, u in rows
    ]


@router.post("/{workspace_id}/invitations", response_model=MemberOut, status_code=201,
             dependencies=[rate_limit(20, 600)])
def invite(body: InviteIn, ctx: Admin, request: Request):
    if ctx.workspace.workspace_type == "personal":
        raise AppError(409, "PERSONAL_WORKSPACE")
    if body.role == "admin" and ctx.membership.role != "owner":
        raise AppError(403, "ROLE_FORBIDDEN")
    # shortcut: invitees must already be registered (no email delivery); add tokenized email
    # invitations when an email provider is configured.
    invitee = ctx.db.scalar(select(User).where(User.email == body.email.lower()))
    if not invitee:
        raise AppError(404, "USER_NOT_FOUND")
    exists = ctx.db.scalar(
        select(WorkspaceMember.id).where(
            WorkspaceMember.workspace_id == ctx.workspace.id, WorkspaceMember.user_id == invitee.id
        )
    )
    if exists:
        raise AppError(409, "ALREADY_MEMBER")
    m = WorkspaceMember(
        workspace_id=ctx.workspace.id, user_id=invitee.id, role=body.role, status="invited"
    )
    ctx.db.add(m)
    audit(ctx.db, request, "member.invite", ctx.user.id, ctx.workspace.id, str(invitee.id),
          {"role": body.role})
    ctx.db.commit()
    return MemberOut(
        id=m.id, user_id=invitee.id, email=invitee.email, display_name=invitee.display_name,
        role=m.role, status=m.status,
    )


def _my_invitation(db, user, workspace_id: uuid.UUID) -> WorkspaceMember:
    m = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
            WorkspaceMember.status == "invited",
        )
    )
    if not m:
        raise AppError(404, "NO_INVITATION")
    return m


@router.post("/{workspace_id}/invitations/accept", status_code=204)
def accept(workspace_id: uuid.UUID, user: CurrentUser, db: DB, request: Request):
    m = _my_invitation(db, user, workspace_id)
    m.status, m.joined_at = "active", datetime.now(UTC)
    audit(db, request, "member.accept", user.id, workspace_id)
    db.commit()


@router.post("/{workspace_id}/invitations/decline", status_code=204)
def decline(workspace_id: uuid.UUID, user: CurrentUser, db: DB, request: Request):
    db.delete(_my_invitation(db, user, workspace_id))
    audit(db, request, "member.decline", user.id, workspace_id)
    db.commit()


def _target(ctx, member_id: uuid.UUID) -> WorkspaceMember:
    m = ctx.db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == ctx.workspace.id
        )
    )
    if not m:
        raise AppError(404, "NOT_FOUND")
    if m.role == "owner":
        raise AppError(409, "OWNER_PROTECTED")
    # Admins may only manage members/viewers, not other admins.
    if ctx.membership.role != "owner" and m.role == "admin":
        raise AppError(403, "ROLE_FORBIDDEN")
    return m


@router.patch("/{workspace_id}/members/{member_id}", response_model=MemberOut)
def update_member(member_id: uuid.UUID, body: MemberPatch, ctx: Admin, request: Request):
    m = _target(ctx, member_id)
    if body.role == "admin" and ctx.membership.role != "owner":
        raise AppError(403, "ROLE_FORBIDDEN")
    if body.status == "active" and m.status == "invited":
        raise AppError(409, "NO_INVITATION")  # only the invitee can accept
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(m, k, v)
    audit(ctx.db, request, "member.update", ctx.user.id, ctx.workspace.id, str(m.user_id), changes)
    ctx.db.commit()
    u = ctx.db.get(User, m.user_id)
    return MemberOut(
        id=m.id, user_id=u.id, email=u.email, display_name=u.display_name, role=m.role,
        status=m.status,
    )


@router.delete("/{workspace_id}/members/{member_id}", status_code=204)
def remove_member(member_id: uuid.UUID, ctx: Admin, request: Request):
    m = _target(ctx, member_id)
    audit(ctx.db, request, "member.remove", ctx.user.id, ctx.workspace.id, str(m.user_id))
    ctx.db.delete(m)
    ctx.db.commit()
