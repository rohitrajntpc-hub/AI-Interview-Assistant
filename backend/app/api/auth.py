from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import settings
from app.core.rate_limit import RateLimiter
from app.database import get_db
from app.models import User
from app.schemas.auth import (
    AuthResult,
    DeleteAccount,
    Login,
    Profile,
    ProfilePatch,
    Register,
)
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)
auth_limit = Depends(RateLimiter(20, 60))
refresh_limit = Depends(RateLimiter(90, 60))
DB = Annotated[Session, Depends(get_db)]
Refresh = Annotated[str | None, Cookie(alias="interview_refresh")]


def require_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin not in settings.origins:
        raise HTTPException(403, "This origin cannot use session cookies.")


def current_user(db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if not credentials:
        raise HTTPException(401, "Please sign in.")
    user = db.get(User, auth.access_subject(credentials.credentials))
    if not user:
        raise HTTPException(401, "Please sign in.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def clear_cookie(response: Response):
    response.delete_cookie("interview_refresh", path=settings.cookie_path, secure=settings.cookie_secure,
                           httponly=True, samesite=settings.cookie_samesite)


def signed_in(response: Response, db: Session, user: User) -> AuthResult:
    token = auth.issue_refresh(db, user)
    db.commit()
    response.set_cookie("interview_refresh", token, httponly=True, secure=settings.cookie_secure,
                        samesite=settings.cookie_samesite, path=settings.cookie_path,
                        max_age=int(auth.REFRESH_TTL.total_seconds()))
    return AuthResult(access_token=auth.access_token(user.id), user=auth.profile(user))


@router.post("/register", status_code=202, dependencies=[auth_limit, Depends(require_origin)])
def register(payload: Register, db: DB) -> dict[str, str]:
    auth.create_user(db, payload)
    return {"message": "You can sign in with your email and password or use your existing account."}


@router.post("/login", dependencies=[auth_limit, Depends(require_origin)])
def login(payload: Login, response: Response, db: DB, refresh: Refresh = None) -> AuthResult:
    user = auth.authenticate(db, payload)
    auth.revoke_refresh(db, refresh)
    return signed_in(response, db, user)


@router.post("/refresh", dependencies=[refresh_limit, Depends(require_origin)])
def refresh_session(response: Response, db: DB, refresh: Refresh = None) -> AuthResult:
    return signed_in(response, db, auth.consume_refresh(db, refresh))


@router.post("/logout", status_code=204, dependencies=[refresh_limit, Depends(require_origin)])
def logout(response: Response, db: DB, refresh: Refresh = None):
    auth.revoke_refresh(db, refresh)
    db.commit()
    clear_cookie(response)


@router.get("/me")
def me(user: CurrentUser) -> Profile:
    return auth.profile(user)


@router.patch("/me")
def update_me(payload: ProfilePatch, user: CurrentUser, db: DB) -> Profile:
    for key, value in payload.model_dump(exclude_none=True).items():
        setattr(user.profile, key, value)
    db.commit()
    return auth.profile(user)


@router.delete("/me", status_code=204, dependencies=[auth_limit, Depends(require_origin)])
def delete_account(payload: DeleteAccount, response: Response, user: CurrentUser, db: DB):
    auth.delete_account(db, user, payload.password)
    clear_cookie(response)
