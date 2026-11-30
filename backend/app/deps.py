"""Auth and workspace-authorization dependencies.

Every workspace-scoped route depends on `member(min_role)`, which resolves the caller's
active membership from the token identity; a client-supplied workspace_id is never trusted.
"""

import time
import uuid
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.errors import AppError
from app.models import AuditEvent, User, Workspace, WorkspaceMember
from app.security import decode_token

DB = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)

ROLE_RANK = {"viewer": 0, "member": 1, "admin": 2, "owner": 3}


def user_from_token(db: Session, token: str | None, kind: str) -> User:
    payload = decode_token(token, kind) if token else None
    user = db.get(User, uuid.UUID(payload["sub"])) if payload else None
    if not user or not user.is_active or user.token_version != payload["ver"]:
        raise AppError(401, "UNAUTHENTICATED")
    return user


def current_user(
    db: DB, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    return user_from_token(db, creds.credentials if creds else None, "access")


CurrentUser = Annotated[User, Depends(current_user)]


@dataclass
class Ctx:
    db: Session
    user: User
    workspace: Workspace
    membership: WorkspaceMember


def member(min_role: str = "viewer") -> Callable[..., Ctx]:
    def dep(workspace_id: uuid.UUID, db: DB, user: CurrentUser) -> Ctx:
        row = db.execute(
            select(WorkspaceMember, Workspace)
            .join(Workspace, Workspace.id == WorkspaceMember.workspace_id)
            .where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == user.id,
                WorkspaceMember.status == "active",
            )
        ).first()
        if not row:
            raise AppError(403, "WORKSPACE_FORBIDDEN")
        m, ws = row
        if ROLE_RANK[m.role] < ROLE_RANK[min_role]:
            raise AppError(403, "ROLE_FORBIDDEN")
        return Ctx(db, user, ws, m)

    return dep


Viewer = Annotated[Ctx, Depends(member("viewer"))]
Writer = Annotated[Ctx, Depends(member("member"))]
Admin = Annotated[Ctx, Depends(member("admin"))]
Owner = Annotated[Ctx, Depends(member("owner"))]


def audit(
    db: Session,
    request: Request,
    action: str,
    actor_id: uuid.UUID | None = None,
    workspace_id: uuid.UUID | None = None,
    target: str | None = None,
    detail: dict | None = None,
) -> None:
    """Adds an audit row to the session; committed together with the caller's change."""
    db.add(
        AuditEvent(
            actor_id=actor_id,
            workspace_id=workspace_id,
            action=action,
            target=target,
            detail=detail,
            request_id=getattr(request.state, "request_id", None),
        )
    )


def rate_limit(limit: int, per_seconds: int):
    """Sliding-window limit per client IP for one route (SECURITY.md section 3).

    The client IP is the peer address, or behind the Docker nginx proxy the X-Forwarded-For
    value nginx sets (uvicorn --proxy-headers; see backend/Dockerfile and frontend/nginx.conf).
    shortcut: in-memory and per-process; move to Redis once there are several workers.
    """
    hits: dict[str, deque[float]] = defaultdict(deque)

    def check(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        now = time.monotonic()
        q = hits[request.client.host if request.client else "?"]
        while q and q[0] <= now - per_seconds:
            q.popleft()
        if len(q) >= limit:
            raise AppError(429, "RATE_LIMITED")
        q.append(now)

    return Depends(check)
