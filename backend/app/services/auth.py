import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import settings
from app.models import RefreshSession, User, UserProfile
from app.schemas.auth import Login, Profile, Register
from app.services.storage import lock_owner, remove_user_files

ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=14)
ISSUER = "ai-interview-assistant"
DUMMY_HASH = bcrypt.hashpw(b"unused-password", bcrypt.gensalt())


def now():
    return datetime.now(timezone.utc)


def create_user(db: Session, payload: Register) -> User:
    user = User(email=payload.email.casefold(), password_hash=bcrypt.hashpw(
        payload.password.encode(), bcrypt.gensalt()).decode(), profile=UserProfile(name=payload.name))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "An account with that email already exists.") from error
    return user


def authenticate(db: Session, payload: Login) -> User:
    user = db.scalar(select(User).where(User.email == payload.email.casefold()))
    stored = user.password_hash.encode() if user else DUMMY_HASH
    if not bcrypt.checkpw(payload.password.encode(), stored) or not user:
        raise HTTPException(401, "Email or password is incorrect.")
    return user


def access_token(user_id: str) -> str:
    return jwt.encode({"sub": user_id, "iss": ISSUER, "iat": now(), "exp": now() + ACCESS_TTL},
                      settings.jwt_secret.get_secret_value(), algorithm="HS256")


def access_subject(token: str) -> str:
    try:
        return jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"],
                          issuer=ISSUER, options={"require": ["sub", "exp", "iat"]})["sub"]
    except jwt.InvalidTokenError as error:
        raise HTTPException(401, "Your session has expired.") from error


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_refresh(db: Session, user: User) -> str:
    raw = secrets.token_urlsafe(48)
    db.execute(delete(RefreshSession).where(RefreshSession.user_id == user.id, RefreshSession.expires_at <= now()))
    db.add(RefreshSession(digest=digest(raw), user_id=user.id, expires_at=now() + REFRESH_TTL))
    return raw


def consume_refresh(db: Session, raw: str | None) -> User:
    if not raw:
        raise HTTPException(401, "Please sign in.")
    user_id = db.scalar(delete(RefreshSession).where(
        RefreshSession.digest == digest(raw), RefreshSession.expires_at > now(),
    ).returning(RefreshSession.user_id))
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(401, "Please sign in.")
    return user


def revoke_refresh(db: Session, raw: str | None):
    if raw:
        db.execute(delete(RefreshSession).where(RefreshSession.digest == digest(raw)))


def profile(user: User) -> Profile:
    return Profile(id=user.id, email=user.email, name=user.profile.name, voice=user.profile.voice,
                   language=user.profile.language, theme=user.profile.theme,
                   default_interviewer_persona=user.profile.default_interviewer_persona,
                   voice_rate=user.profile.voice_rate, voice_pitch=user.profile.voice_pitch,
                   voice_muted=user.profile.voice_muted)


def delete_account(db: Session, user: User, password: str):
    if not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
        raise HTTPException(400, "Password is incorrect.")
    lock_owner(db, user.id)
    with remove_user_files(user.id):
        db.delete(user)
        db.commit()
