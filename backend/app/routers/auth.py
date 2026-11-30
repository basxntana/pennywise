from fastapi import APIRouter, Request
from sqlalchemy import select

from app.deps import DB, CurrentUser, audit, rate_limit, user_from_token
from app.errors import AppError
from app.models import User
from app.schemas import LoginIn, RefreshIn, RegisterIn, TokenOut, UserOut, UserPatch
from app.security import create_token, hash_password, verify_password
from app.services import create_workspace

router = APIRouter(tags=["auth"])


def _tokens(user: User) -> TokenOut:
    return TokenOut(
        access_token=create_token(user.id, user.token_version, "access"),
        refresh_token=create_token(user.id, user.token_version, "refresh"),
    )


@router.post("/auth/register", response_model=TokenOut, status_code=201,
             dependencies=[rate_limit(5, 600)])
def register(body: RegisterIn, db: DB, request: Request):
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
    return _tokens(user)


@router.post("/auth/login", response_model=TokenOut, dependencies=[rate_limit(10, 60)])
def login(body: LoginIn, db: DB, request: Request):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(body.password, user.password_hash if user else None) or not (
        user and user.is_active
    ):
        audit(db, request, "auth.login_failed", user.id if user else None)
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS")
    audit(db, request, "auth.login", user.id)
    db.commit()
    return _tokens(user)


@router.post("/auth/refresh", response_model=TokenOut, dependencies=[rate_limit(30, 60)])
def refresh(body: RefreshIn, db: DB):
    return _tokens(user_from_token(db, body.refresh_token, "refresh"))


@router.post("/auth/logout", status_code=204)
def logout(user: CurrentUser, db: DB, request: Request):
    # Revokes all of this user's sessions (every device).
    user.token_version += 1
    audit(db, request, "auth.logout", user.id)
    db.commit()


@router.get("/users/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.patch("/users/me", response_model=UserOut)
def update_me(body: UserPatch, user: CurrentUser, db: DB):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return user
