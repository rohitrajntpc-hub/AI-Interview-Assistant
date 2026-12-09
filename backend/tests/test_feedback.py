import json
from io import BytesIO

import httpx
from pypdf import PdfReader

from app.ai.provider import OpenAIProvider
from app.schemas.evaluation import AssessmentInput
from app.services import evaluation, reports
from test_auth import account, token
from test_live import create, submit


def test_evaluation_and_report_pdf(client):
    owner, *_ = account(client)
    other, *_ = account(client, "Other")
    headers = token(owner)
    url = create(client, headers)
    interview_id = url.rsplit("/", 1)[-1]
    report_url = "/reports/" + interview_id
    assert client.get(report_url, headers=headers).status_code == 404
    q1 = client.post(url + "/start", headers=headers).json()["current_question"]
    q2 = submit(client, url, headers, q1, "I built and maintained API services.").json()["current_question"]
    assert submit(client, url, headers, q2, "I use MVCC and confirm the transaction boundary.").status_code == 200
    assert client.post(url + "/complete", headers=headers).status_code == 200
    report = client.get(report_url, headers=headers).json()
    assert report["source"] == "mock"
    assert report["answered_questions"] == 2
    first, second, unanswered = report["questions"]
    assert first["evaluation"]["rubric"] == "behavioral"
    assert second["evaluation"]["rubric"] == "technical"
    assert second["evaluation"]["assessment"]["scores"]["technical_accuracy"] == 7
    assert second["evaluation"]["confidence_label"] == "estimated"
    assert unanswered["answer"] is None and unanswered["evaluation"] is None
    assert report["summary"]["metrics"]["technical"] == 7
    assert report["overall"] == round((first["evaluation"]["overall"] + second["evaluation"]["overall"]) / 2, 2)
    assert len(client.get("/reports", headers=headers).json()) == 1
    assert client.get("/reports", headers=token(other)).json() == []
    assert client.get(report_url, headers=token(other)).status_code == 404
    assert client.get(report_url + "/pdf", headers=token(other)).status_code == 404

    pdf = client.get(report_url + "/pdf", headers=headers)
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["cache-control"] == "private, no-store"
    reader = PdfReader(BytesIO(pdf.content))
    words = " ".join(page.extract_text() for page in reader.pages)
    assert "Demo mode - not real AI evaluation" in words
    assert "I use MVCC and confirm the transaction boundary." in words
    assert client.get(report_url + "/pdf", headers=headers).content == pdf.content
    assert client.post("/ai/generate-feedback", headers=headers, json={"interview_id": interview_id}).json() == report

    from app.core import settings
    file = settings.report_dir / owner.json()["user"]["id"] / (interview_id + ".pdf")
    assert file.exists()
    assert client.request("DELETE", "/auth/me", headers=headers, json={"password": "long-test-password"}).status_code == 204
    assert not file.exists()


def test_empty_report_and_standalone_assessment(client):
    owner, *_ = account(client)
    headers = token(owner)
    url = create(client, headers)
    client.post(url + "/start", headers=headers)
    client.post(url + "/complete", headers=headers)
    report = client.get("/reports/" + url.rsplit("/", 1)[-1], headers=headers).json()
    assert report["overall"] is None and report["summary"]["metrics"]["confidence"] is None

    payload = {"prompt": "How do you ensure correctness?", "category": "technical",
               "answer": "Um I first determine invariants.", "mode": "voice", "pause_seconds": 13}
    result = client.post("/ai/evaluate-answer", headers=headers, json=payload)
    assert result.status_code == 200
    assert result.json()["source"] == "mock"
    assert result.json()["confidence"] < 6.5
    assert client.post("/ai/evaluate-answer", headers=headers, json={**payload, "pause_seconds": -1}).status_code == 422


def test_openai_schema_error_retries_once(monkeypatch):
    calls = []
    charges = []
    reply = evaluation.mock_assessment("technical")

    def respond(request):
        calls.append(json.loads(request.content))
        invalid = {**reply, "scores": {**reply["scores"], "technical_accuracy": 25}}
        content = json.dumps(invalid if len(calls) == 1 else reply)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **options: original(transport=httpx.MockTransport(respond), **options))
    payload = AssessmentInput(prompt="Explain your approach to verifying correctness.", category="technical", answer="Use invariants.")
    result = evaluation.assess(OpenAIProvider("test-only", "test-model"), payload, charge=charges.append)
    assert len(calls) == len(charges) == 2
    assert result.source == "openai" and result.assessment.scores.technical_accuracy == 7


def test_regenerates_pre_evaluation_completed_session(client):
    from sqlalchemy import delete
    from app.database import get_db
    from app.main import app
    from app.models.evaluation import Evaluation, FeedbackReport

    owner, *_ = account(client)
    headers = token(owner)
    url = create(client, headers)
    interview_id = url.rsplit("/", 1)[-1]
    first = client.post(url + "/start", headers=headers).json()["current_question"]
    assert submit(client, url, headers, first).status_code == 200
    completed = client.post(url + "/complete", headers=headers).json()["completed_at"]
    generator = app.dependency_overrides[get_db]()
    database = next(generator)
    try:
        database.execute(delete(Evaluation))
        database.execute(delete(FeedbackReport))
        database.commit()
    finally:
        generator.close()
    assert client.get("/reports/" + interview_id, headers=headers).status_code == 404
    result = client.post("/ai/generate-feedback", headers=headers, json={"interview_id": interview_id})
    assert result.status_code == 200, result.text
    assert result.json()["completed_at"] == completed
    assert result.json()["questions"][0]["evaluation"]["source"] == "mock"
