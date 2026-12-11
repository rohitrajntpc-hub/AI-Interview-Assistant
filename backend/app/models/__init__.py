from datetime import datetime
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String, false, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.core.personas import PersonaPreference
from app.schemas.auth import Language, Theme


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    profile: Mapped["UserProfile"] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    voice: Mapped[str] = mapped_column(String(150), default="")
    language: Mapped[Language] = mapped_column(String(16), default="en-US")
    theme: Mapped[Theme] = mapped_column(String(12), default="light")
    default_interviewer_persona: Mapped[PersonaPreference] = mapped_column(String(20), server_default="random")
    voice_rate: Mapped[float] = mapped_column(Float, server_default="1")
    voice_pitch: Mapped[float] = mapped_column(Float, server_default="1")
    voice_muted: Mapped[bool] = mapped_column(Boolean, server_default=false())


class RefreshSession(Base):
    __tablename__ = "auth_refresh_sessions"
    __table_args__ = (Index("ix_auth_refresh_sessions_user_created", "user_id", "created_at"),)
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
