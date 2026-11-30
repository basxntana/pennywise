from fastapi import APIRouter, Request, Response
from sqlalchemy import delete, func, select

from app.config import settings
from app.deps import DB, CurrentUser, audit, rate_limit, user_from_token
from app.errors import AppError
from app.models import User, Workspace, WorkspaceMember
from app.schemas import DeleteAccountIn, LoginIn, RegisterIn, TokenOut, UserOut, UserPatch
from app.security import create_token, hash_password, verify_password
from app.services import create_workspace

router = APIRouter(tags=["auth"])

# The refresh token never reaches JavaScript: HttpOnly cookie scoped to the auth endpoints.
# CSRF: SameSite=Strict, plus a custom header that a cross-site form cannot send and that a
# cross-origin fetch can only send after a CORS preflight, which only allowed origins pass.
COOKIE = "pw_refresh"
COOKIE_PATH = "/api/v1/auth"
CSRF_HEADER = "x-requested-with"


def _tokens(user: User, response: Response) -> TokenOut:
    response.set_cookie(
        COOKIE, create_token(user.id, user.token_version, "refresh"),
        max_age=settings.refresh_token_days * 86400, path=COOKIE_PATH,
        httponly=True, secure=settings.cookie_secure, samesite="strict",
    )
    return TokenOut(access_token=create_token(user.id, user.token_version, "access"))


def _clear_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True,
                           secure=settings.cookie_secure, samesite="strict")


def _cookie_user(db, request: Request) -> User:
    if not request.headers.get(CSRF_HEADER):
        raise AppError(403, "CSRF_REJECTED")
    return user_from_token(db, request.cookies.get(COOKIE), "refresh")


@router.post("/auth/register", response_model=TokenOut, status_code=201,
             dependencies=[rate_limit(5, 600)])
def register(body: RegisterIn, db: DB, request: Request, response: Response):
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise AppError(409, "EMAIL_TAKEN")
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        display_name=body.display_name,
        preferred_language=body.preferred_language,
        token_version=0,
    )
    db.add(user)
    db.flush()
    name = "Pribadi" if body.preferred_language == "id" else "Personal"
    ws = create_workspace(db, user.id, name, "personal")
    audit(db, request, "user.register", user.id)
    audit(db, request, "workspace.create", user.id, ws.id)
    db.commit()
    return _tokens(user, response)


@router.post("/auth/login", response_model=TokenOut, dependencies=[rate_limit(10, 60)])
def login(body: LoginIn, db: DB, request: Request, response: Response):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(body.password, user.password_hash if user else None) or not (
        user and user.is_active
    ):
        audit(db, request, "auth.login_failed", user.id if user else None)
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS")
    audit(db, request, "auth.login", user.id)
    db.commit()
    return _tokens(user, response)


@router.post("/auth/refresh", response_model=TokenOut, dependencies=[rate_limit(30, 60)])
def refresh(db: DB, request: Request, response: Response):
    return _tokens(_cookie_user(db, request), response)


@router.post("/auth/logout", status_code=204)
def logout(db: DB, request: Request, response: Response):
    """Identified by the refresh cookie, so it works even after the access token expired.
    Revokes all of this user's sessions (every device) and always clears the cookie."""
    try:
        user = _cookie_user(db, request)
    except AppError:
        user = None
    if user:
        user.token_version += 1
        audit(db, request, "auth.logout", user.id)
        db.commit()
    _clear_cookie(response)


@router.get("/users/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.patch("/users/me", response_model=UserOut)
def update_me(body: UserPatch, user: CurrentUser, db: DB):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return user


@router.delete("/users/me", status_code=204, dependencies=[rate_limit(5, 600)])
def delete_me(body: DeleteAccountIn, user: CurrentUser, db: DB, request: Request,
              response: Response):
    """Delete the account (SECURITY.md section 8).

    Workspaces where the user is the only member are deleted with all their data. Membership
    of shared workspaces is removed; records the user created there stay with the workspace
    but point to an anonymized user row (no email, name or password remains). Owning a
    workspace that still has other members blocks deletion, so nobody loses shared data.
    """
    if not verify_password(body.password, user.password_hash):
        raise AppError(403, "WRONG_PASSWORD")
    mine = db.scalars(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)).all()
    others = dict(db.execute(
        select(WorkspaceMember.workspace_id, func.count())
        .where(WorkspaceMember.workspace_id.in_([m.workspace_id for m in mine]),
               WorkspaceMember.user_id != user.id)
        .group_by(WorkspaceMember.workspace_id)).all())
    if any(m.role == "owner" and others.get(m.workspace_id) for m in mine):
        raise AppError(409, "OWNS_SHARED_WORKSPACE")
    solo = [m.workspace_id for m in mine if not others.get(m.workspace_id)]
    db.execute(delete(WorkspaceMember).where(WorkspaceMember.user_id == user.id))
    if solo:  # the database cascades to every row in these workspaces
        db.execute(delete(Workspace).where(Workspace.id.in_(solo)))
    audit(db, request, "user.delete", user.id)
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.password_hash = "!"  # not an Argon2 hash: nothing verifies against it
    user.display_name = None
    user.is_active = False
    user.token_version += 1
    db.commit()
    _clear_cookie(response)
