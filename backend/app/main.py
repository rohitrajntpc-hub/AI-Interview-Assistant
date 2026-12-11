import json
import logging
import time
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import DB
from app.api.auth import router as auth_router
from app.api.interviews import router as interview_router
from app.api.live import router as live_router
from app.api.reports import router as reports_router
from app.api.resumes import router as resume_router
from app.core import settings
from app.core.request_limits import RequestLimits

logger = logging.getLogger("interview.requests")


@asynccontextmanager
async def lifespan(app: FastAPI):
    for directory in (settings.uploads, settings.reports, settings.logs):
        directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(settings.logs / "requests.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        yield
    finally:
        logger.removeHandler(handler)
        handler.close()


app = FastAPI(title="AI Interview Assistant", version="1.1.0", lifespan=lifespan)
app.add_middleware(RequestLimits)
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Request-ID"])


@app.middleware("http")
async def request_log(request: Request, call_next):
    request_id = str(uuid4())
    request.state.request_id = request_id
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


VALIDATION_MESSAGES = {
    "missing": "This field is required.",
    "string_too_short": "The value is too short.",
    "string_too_long": "The value is too long.",
    "literal_error": "Choose a supported option.",
    "greater_than_equal": "The value is below the supported minimum.",
    "less_than_equal": "The value is above the supported maximum.",
    "uuid_parsing": "A valid identifier is required.",
    "json_invalid": "The request body is not valid JSON.",
}


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    detail = [
        {"loc": item["loc"], "type": item["type"],
         "msg": VALIDATION_MESSAGES.get(item["type"], "Enter a valid value.")}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/health/live")
def liveness():
    return {"status": "ok"}


@app.get("/health")
@app.get("/health/ready")
def readiness(db: DB):
    try:
        db.execute(text("select 1"))
    except SQLAlchemyError as error:
        raise HTTPException(503, "The database is not ready.") from error
    return {"status": "ok", "source": settings.ai_mode}


app.include_router(auth_router)
app.include_router(interview_router)
app.include_router(resume_router)
app.include_router(live_router)
app.include_router(reports_router)
