import re
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.provider import LLMProvider
from app.core import settings
from app.core.request_limits import MAX_PDF_BYTES
from app.models import new_id
from app.models.resume import Resume
from app.schemas.resume import ResumeDetails
from app.services.storage import lock_owner

MAX_PDF_PAGES = 30
MAX_TEXT = 12000
HEADINGS = {
    "education": "education", "skills": "skills", "technical skills": "skills",
    "projects": "projects", "experience": "experience", "work experience": "experience",
    "languages": "languages",
}


def read_pdf(file, filename: str, mime: str) -> tuple[bytes, str]:
    if not filename.lower().endswith(".pdf") or mime.lower() != "application/pdf":
        raise HTTPException(415, "Upload a PDF file.")
    contents = file.read(MAX_PDF_BYTES + 1)
    if len(contents) > MAX_PDF_BYTES:
        raise HTTPException(413, "The PDF must be 5 MB or smaller.")
    if not contents.startswith(b"%PDF-"):
        raise HTTPException(415, "The file does not have a valid PDF signature.")
    try:
        reader = PdfReader(BytesIO(contents))
        if reader.is_encrypted:
            raise HTTPException(422, "Upload an unlocked PDF.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise HTTPException(422, "Upload a PDF with 30 pages or fewer.")
        remaining = MAX_TEXT
        sections = []
        for page in reader.pages:
            value = (page.extract_text() or "")[:remaining]
            sections.append(value)
            remaining -= len(value)
            if not remaining:
                break
    except (PdfReadError, ValueError, KeyError, TypeError, IndexError, OSError, RecursionError) as error:
        raise HTTPException(422, "Could not read this PDF.") from error
    text = "\n".join(sections).strip()
    if not text:
        raise HTTPException(422, "No selectable text was found. Upload a text-based PDF.")
    return contents, text


def mock_details(text: str) -> dict:
    fields: dict[str, list[str]] = {key: [] for key in set(HEADINGS.values())}
    lines = [line.strip(" •\t-") for line in text.splitlines() if line.strip(" •\t-")]
    first = lines[0] if lines else ""
    name = first if re.fullmatch(r"[^\W\d_]+(?:[ .'-][^\W\d_]+){1,5}", first) and first.casefold() not in HEADINGS else None
    section = None
    for line in lines:
        title, separator, value = line.partition(":")
        key = HEADINGS.get(title.strip().casefold())
        if key:
            section = key
            line = value.strip() if separator else ""
        if section and line:
            pieces = line.split(",") if section in ("skills", "languages") else [line]
            for piece in pieces:
                piece = piece.strip()[:280]
                if piece and piece not in fields[section] and len(fields[section]) < (40 if section == "skills" else 20):
                    fields[section].append(piece)
    return {"name": name, **fields}


def owned_resume(db: Session, user_id: str, resume_id: str) -> Resume:
    row = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))
    if not row:
        raise HTTPException(404, "Resume not found.")
    return row


def file_path(user_id: str, resume_id: str) -> Path:
    return settings.uploads / user_id / (resume_id + ".pdf")


def upload(db: Session, user_id: str, file, filename: str, mime: str, provider: LLMProvider) -> Resume:
    contents, text = read_pdf(file, filename, mime)
    details = provider.generate(
        ResumeDetails, "Extract resume fields from the supplied text. Preserve factual claims and use empty lists "
        "or null for missing fields. Never infer identity, experience, education or skills.",
        {"resume_text": text}, fallback=lambda: mock_details(text), max_output=1200,
    )
    display_name = "".join(ch for ch in Path(filename.replace("\\", "/")).name if ch.isprintable()).strip()
    row = Resume(id=new_id(), user_id=user_id, filename=display_name[:220] or "resume.pdf",
                 source=provider.source, details=details.model_dump())
    lock_owner(db, user_id)
    path = file_path(user_id, row.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as output:
            output.write(contents)
        db.add(row)
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return row


def remove(db: Session, user_id: str, resume_id: str):
    lock_owner(db, user_id)
    row = owned_resume(db, user_id, resume_id)
    path = file_path(user_id, resume_id)
    pending = path.with_suffix(".deleting")
    if path.exists():
        path.replace(pending)
    try:
        db.delete(row)
        db.commit()
    except Exception:
        if pending.exists():
            pending.replace(path)
        raise
    pending.unlink(missing_ok=True)
