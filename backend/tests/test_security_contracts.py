from test_auth import account, token
from test_live import SETUP
from test_resumes import sample_pdf


def test_validation_errors_do_not_echo_rejected_values(client):
    invalid = "test-credential" * 8
    response = client.post("/auth/register", json={"email": "test@example.com", "name": "Test", "password": invalid})
    assert response.status_code == 422
    assert invalid not in response.text
    assert "input" not in response.json()["detail"][0]
    assert response.headers["X-Request-ID"]


def test_request_body_budget_with_or_without_length_header(client):
    data = b" " * (5 * 1024 * 1024 + 65 * 1024)
    owner, *_ = account(client)
    headers = {**token(owner), "Content-Type": "application/pdf"}
    for contents in (data, iter([data[:17], data[17:]])):
        response = client.post("/resume/upload", headers=headers, content=contents)
        assert response.status_code == 413
        assert response.headers["X-Request-ID"]


def test_cross_account_operations_return_not_found(client):
    owner, *_ = account(client)
    other, *_ = account(client, "Other")
    own, foreign = token(owner), token(other)
    uploaded = client.post("/resume/upload", headers=own, files={
        "file": ("resume.pdf", sample_pdf(["Ada Example", "Skills: Python"]), "application/pdf"),
    })
    assert uploaded.status_code == 201
    resume = uploaded.json()["id"]
    assert client.get("/resume", headers=foreign).json() == []
    assert client.delete("/resume/" + resume, headers=foreign).status_code == 404
    assert client.post("/interviews/create", headers=foreign, json={**SETUP, "resume_id": resume}).status_code == 404
    interview = client.post("/interviews/create", headers=own, json={**SETUP, "resume_id": resume})
    id_ = interview.json()["id"]
    base = "/interviews/" + id_
    start = client.post(base + "/start", headers=own).json()
    answer = {"question_id": start["current_question"]["id"], "text": "I wrote regression tests for the API."}
    assert client.get(base, headers=foreign).status_code == 404
    assert client.post(base + "/start", headers=foreign).status_code == 404
    assert client.post(base + "/answer", headers=foreign, json=answer).status_code == 404
    assert client.post(base + "/complete", headers=foreign).status_code == 404
    assert client.post(base + "/answer", headers=own, json=answer).status_code == 200
    assert client.post(base + "/complete", headers=own).status_code == 200
    assert client.get("/reports/" + id_, headers=foreign).status_code == 404
    assert client.get("/reports/" + id_ + "/pdf", headers=foreign).status_code == 404
    assert client.post("/ai/generate-feedback", headers=foreign, json={"interview_id": id_}).status_code == 404
    assert client.get("/reports", headers=foreign).json() == []


def test_probes_distinguish_database_readiness(client):
    from sqlalchemy.exc import OperationalError

    from app.database import get_db
    from app.main import app

    class UnavailableDatabase:
        def execute(self, query):
            raise OperationalError("SELECT 1", {}, RuntimeError("private database details"))

    original = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = UnavailableDatabase
    try:
        assert client.get("/health/live").json() == {"status": "ok"}
        for endpoint in ("/health", "/health/ready"):
            result = client.get(endpoint)
            assert result.status_code == 503
            assert result.json() == {"detail": "The database is not ready."}
            assert result.headers["X-Request-ID"]
    finally:
        app.dependency_overrides[get_db] = original


def test_encrypted_pdf_is_rejected_before_storage(client):
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter

    owner, *_ = account(client)
    pdf = PdfWriter()
    pdf.append_pages_from_reader(PdfReader(BytesIO(sample_pdf(["Skills: Python"]))))
    pdf.encrypt("test-only-document-password")
    encrypted = BytesIO()
    pdf.write(encrypted)
    headers = token(owner)
    result = client.post("/resume/upload", headers=headers,
                         files={"file": ("resume.pdf", encrypted.getvalue(), "application/pdf")})
    assert result.status_code == 422
    assert client.get("/resume", headers=headers).json() == []
