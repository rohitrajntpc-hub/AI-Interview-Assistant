import shutil
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import settings
from app.models import User


def lock_owner(db: Session, user_id: str):
    from fastapi import HTTPException

    if not db.scalar(select(User.id).where(User.id == user_id).with_for_update()):
        raise HTTPException(401, "Please sign in.")


@contextmanager
def remove_user_files(user_id: str):
    key = str(UUID(user_id))
    staged: list[tuple[Path, Path]] = []
    try:
        for base in {settings.upload_dir.resolve(), settings.report_dir.resolve()}:
            folder = base / key
            pending = base / f"{key}.deleting"
            if folder.exists():
                folder.replace(pending)
                staged.append((folder, pending))
        yield
    except Exception:
        for folder, pending in reversed(staged):
            pending.replace(folder)
        raise
    for _, pending in staged:
        shutil.rmtree(pending)
