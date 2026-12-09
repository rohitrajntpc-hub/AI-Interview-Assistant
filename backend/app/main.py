import json
import logging
import time
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.auth import DB, router as auth_router
from app.api.interviews import router as interview_router
from app.api.resumes import router as resume_router
from app.api.live import router as live_router
from app.api.reports import router as reports_router
from app.core import settings

logger = logging.getLogger("interview.requests")


@asynccontextmanager
async def lifespan(app: FastAPI):
    for directory in (settings.upload_dir, settings.report_dir, settings.log_dir):
        directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(settings.log_dir / "requests.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        yield
    finally:
        logger.removeHandler(handler)
        handler.close()


app = FastAPI(title="AI Interview Assistant", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def request_log(request: Request, call_next):
    request_id = str(uuid4())
    started = time.monotonic()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        response.headers.setdefault("Cache-Control", "no-store")
        return response
    finally:
        route = request.scope.get("route")
        logger.info(json.dumps({"request_id": request_id, "method": request.method,
                                "route": getattr(route, "path", "unmatched"), "status": status,
                                "duration_ms": round((time.monotonic() - started) * 1000, 1)}))


@app.get("/health")
def health(db: DB):
    db.execute(text("select 1"))
    return {"status": "ok", "source": settings.ai_mode}


app.include_router(auth_router)

app.include_router(interview_router)
app.include_router(resume_router)
app.include_router(live_router)
app.include_router(reports_router)
