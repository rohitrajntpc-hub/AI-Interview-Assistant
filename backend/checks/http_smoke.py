"""Exercise normal API contracts over local HTTP with disposable accounts."""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from typing import get_args
from uuid import uuid4

import httpx
import jwt
from pypdf import PdfReader
from reportlab.pdfgen import canvas

from app.core import settings
from app.core.personas import PERSONAS
from app.schemas.interview import Role
from app.services.auth import ISSUER, now

URL = "http://127.0.0.1:8011"
PASSWORD = "self-test-only-passphrase"
CANARY = "rejected-selftest-input-" * 6


def call(client: httpx.Client, method: str, path: str, status: int, **kwargs) -> httpx.Response:
    response = client.request(method, path, **kwargs)
    assert response.status_code == status, f"{method} {path} expected {status}, got {response.status_code}"
    assert "Traceback (most recent call last)" not in response.text
    assert CANARY not in response.text
    return response


def document() -> bytes:
    result = BytesIO()
    pdf = canvas.Canvas(result)
    pdf.drawString(50, 750, "Ada Lovelace")
    pdf.drawString(50, 725, "Skills: Python, SQL")
    pdf.drawString(50, 700, "Projects: Interview practice tool")
    pdf.save()
    return result.getvalue()


def register(client: httpx.Client, name: str) -> tuple[str, dict]:
    email = f"selftest-{uuid4().hex}@example.com"
    call(client, "POST", "/auth/register", 202, json={"email": email, "name": name, "password": PASSWORD})
    response = call(client, "POST", "/auth/login", 200, json={"email": email, "password": PASSWORD})
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
    return email, response.json()


def startup() -> None:
    for _ in range(100):
        try:
            if httpx.get(URL + "/health/ready", timeout=1, trust_env=False).status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(.15)
    raise RuntimeError("The local HTTP smoke test server did not become ready")


def check_auth(client: httpx.Client, email: str, user_id: str):
    signed = call(client, "POST", "/auth/login", 200, json={"email": email, "password": PASSWORD})
    old = signed.cookies["interview_refresh"]
    rotated = call(client, "POST", "/auth/refresh", 200)
    client.headers["Authorization"] = "Bearer " + rotated.json()["access_token"]
    assert rotated.cookies["interview_refresh"] != old
    with httpx.Client(base_url=URL, trust_env=False, cookies={"interview_refresh": old}) as stale:
        call(stale, "POST", "/auth/refresh", 401)
    assert call(client, "GET", "/auth/me", 200).json()["id"] == user_id
    call(client, "PATCH", "/auth/me", 200, json={"voice_rate": 1.1})
    claims = {"sub": user_id, "iss": ISSUER, "iat": now() - timedelta(hours=2), "exp": now() - timedelta(hours=1)}
    expired = jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    head, body, signature = rotated.json()["access_token"].split(".")
    replacement = "A" if signature[0] != "A" else "B"
    corrupted = ".".join((head, body, replacement + signature[1:]))
    for credential in (expired, corrupted):
        call(client, "GET", "/auth/me", 401, headers={"Authorization": "Bearer " + credential})
    print("Registration, sign-in, profile, cookie rotation, expired and modified credentials passed.")


def check_interview(owner: httpx.Client, other: httpx.Client):
    valid = document()
    for filename, data, mime, status in (
        ("resume.txt", b"A text file", "text/plain", 415),
        ("resume.pdf", b"MZ This is a file-type test", "application/pdf", 415),
        ("resume.pdf", b"%PDF-" + b" " * (5 * 1024 * 1024), "application/pdf", 413),
    ):
        call(owner, "POST", "/resume/upload", status, files={"file": (filename, data, mime)})
    resume = call(owner, "POST", "/resume/upload", 201, files={"file": ("resume.pdf", valid, "application/pdf")}).json()
    assert "Python" in resume["details"]["skills"]
    assert call(other, "GET", "/resume", 200).json() == []
    call(other, "DELETE", "/resume/" + resume["id"], 404)
    choices = ["maya", "sofia", "alex", "daniel", "random"]
    setups = []
    for index, role in enumerate(get_args(Role)):
        payload = {"role": role, "difficulty": "Medium", "level": "Entry", "duration": 10,
                   "resume_id": resume["id"], "interviewer_persona_id": choices[index % len(choices)]}
        created = call(owner, "POST", "/interviews/create", 201, json=payload).json()
        assert created["interviewer_persona_id"] in PERSONAS
        if choices[index % len(choices)] != "random":
            assert created["interviewer_persona_id"] == choices[index % len(choices)]
        setups.append(created)
    bad = {**payload, "interviewer_persona_id": "missing-persona"}
    call(owner, "POST", "/interviews/create", 422, json=bad)
    base = "/interviews/" + setups[0]["id"]
    call(other, "GET", base, 404)
    call(other, "POST", base + "/start", 404)
    first = call(owner, "POST", base + "/start", 200).json()
    intro = first["current_question"]["id"]
    endpoint = base + "/answer"
    for text in ("", "x" * 10000):
        call(owner, "POST", endpoint, 422, json={"question_id": intro, "text": text})
    submitted = {"question_id": intro, "turn_id": str(uuid4()), "text": "I built an API for practice interviews."}
    call(other, "POST", endpoint, 404, json=submitted)
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda _: call(owner, "POST", endpoint, 200, json=submitted).json(), range(2)))
    assert all(reply["answered_questions"] == 1 for reply in replies)
    second = call(owner, "GET", base, 200).json()
    assert second["current_question"]["category"] == "technical"
    replied = call(owner, "POST", endpoint, 200, json={
        "question_id": second["current_question"]["id"],
        "text": "I used a generator so the entire result would not be held in memory.",
    }).json()
    assert replied["current_question"]["is_follow_up"]
    assert all("overall" not in item for item in replied["conversation"])
    call(owner, "POST", base + "/complete", 200)
    call(owner, "POST", endpoint, 409, json={"question_id": replied["current_question"]["id"], "text": "Late answer"})
    report = "/reports/" + first["id"]
    call(other, "GET", report, 404)
    call(other, "GET", report + "/pdf", 404)
    scored = call(owner, "GET", report, 200).json()
    assert scored["source"] == "mock" and 0 <= scored["overall"] <= 10
    pdf = call(owner, "GET", report + "/pdf", 200)
    assert pdf.headers["content-type"] == "application/pdf"
    assert PdfReader(BytesIO(pdf.content)).pages
    call(owner, "DELETE", "/resume/" + resume["id"], 204)
    for setup, candidate, expected in (
        (setups[1], "Are you a real person?", "disclosure"),
        (setups[2], "I don't know", "hint"),
        (setups[3], "I'm a little nervous", "encouragement"),
    ):
        path = "/interviews/" + setup["id"]
        started = call(owner, "POST", path + "/start", 200).json()
        spoken = call(owner, "POST", path + "/answer", 200, json={
            "question_id": started["current_question"]["id"], "text": candidate,
        }).json()["conversation"][-1]
        assert spoken["kind"] == expected
        print(f"{setup['interviewer_persona_id']} ({expected}) | Candidate: {candidate} | Interviewer: {spoken['spoken_text']}")
    print(f"File validation, {len(setups)} roles, all persona choices, isolation, concurrency, resume, report and PDF passed.")


def main() -> None:
    path = Path(sys.argv[1]).resolve()
    env = {**os.environ, "AI_MODE": "mock", "LOG_DIR": str(path.parent / "http-requests"), "COOKIE_SECURE": "false"}
    with path.open("wb") as log:
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011"],
                                   stdout=log, stderr=subprocess.STDOUT, env=env,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            startup()
            with httpx.Client(base_url=URL, timeout=20, trust_env=False) as owner, httpx.Client(base_url=URL, timeout=20, trust_env=False) as other:
                email, profile = register(owner, "Smoke owner")
                register(other, "Smoke other")
                try:
                    call(owner, "POST", "/auth/register", 422, json={
                        "email": "invalid@example.com", "name": "Test", "password": CANARY,
                    })
                    check_auth(owner, email, profile["user"]["id"])
                    check_interview(owner, other)
                finally:
                    for client in (owner, other):
                        call(client, "DELETE", "/auth/me", 204, json={"password": PASSWORD})
                for _ in range(24):
                    result = owner.post("/auth/login", json={"email": email, "password": PASSWORD})
                    if result.status_code == 429:
                        break
                    assert result.status_code == 401
                else:
                    raise AssertionError("Expected login rate limiting")
                print("Account cleanup, rejected-input redaction, and login throttling passed.")
        finally:
            process.terminate()
            process.wait(timeout=10)
    assert CANARY not in (path.parent / "http-requests" / "requests.log").read_text(encoding="utf-8")


if __name__ == "__main__":
    main()
