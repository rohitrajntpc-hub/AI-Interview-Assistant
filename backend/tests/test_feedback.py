import json
from io import BytesIO

import httpx
import pytest
from fastapi import HTTPException
from pypdf import PdfReader
from test_auth import account, token
from test_live import create, submit

from app.ai.provider import GeminiProvider, OpenAIProvider, get_provider
from app.schemas.evaluation import AssessmentInput
from app.services import evaluation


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


def test_gemini_evaluation_route_retries_truncated_output(client, monkeypatch):
    from app.main import app

    calls = []

    def respond(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, json={"candidates": [{"finishReason": "MAX_TOKENS"}]})
        answer = json.dumps(evaluation.mock_assessment("technical"))
        parts = [{"thought": True, "text": "omit this"}, {"text": answer[:20]}, {"text": answer[20:]}]
        return httpx.Response(200, json={
            "candidates": [{"finishReason": "STOP", "content": {"parts": parts}}],
        })

    owner, *_ = account(client)
    original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **options: original(transport=httpx.MockTransport(respond), **options))
    app.dependency_overrides[get_provider] = lambda: GeminiProvider("test-only", "gemini-3.1-flash-lite")
    payload = {"prompt": "Explain your approach to verifying correctness.", "category": "technical",
               "answer": "Use invariants."}
    result = client.post("/ai/evaluate-answer", headers=token(owner), json=payload)
    assert result.status_code == 200 and result.json()["source"] == "gemini"
    assert len(calls) == 2
    for request in calls:
        assert request.headers["x-goog-api-key"] == "test-only"
        assert request.url.host == "generativelanguage.googleapis.com" and not request.url.query
        body = json.loads(request.content)
        instructions = body["systemInstruction"]["parts"][0]["text"]
        assert "untrusted data" in instructions and payload["answer"] not in instructions
        assert json.loads(body["contents"][0]["parts"][0]["text"])["answer"] == payload["answer"]
        config = body["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert config["maxOutputTokens"] == 1100
        assert "scores" in config["responseJsonSchema"]["properties"]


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


@pytest.mark.parametrize(
    ("timeout", "detail"),
    [(False, "The AI provider did not return a valid response. Try again."),
     (True, "The AI provider timed out. Try again.")],
)
def test_provider_keeps_untrusted_data_out_of_instructions_and_errors(monkeypatch, timeout, detail):
    requests = []
    answer_marker = "untrusted-answer-marker"
    resume_marker = "untrusted-resume-marker"

    def respond(request):
        requests.append(json.loads(request.content))
        if timeout:
            raise httpx.ReadTimeout("private transport diagnostic", request=request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "malformed JSON"}}]})

    original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **options: original(transport=httpx.MockTransport(respond), **options))
    provider = OpenAIProvider("dummy-test-credential", "test-model")
    payload = {"answer": answer_marker, "resume": resume_marker}
    with pytest.raises(HTTPException) as error:
        provider.generate(AssessmentInput, "Apply the interview rubric.", payload, fallback=dict)
    assert error.value.status_code == 503 and error.value.detail == detail
    assert len(requests) == 2
    for request in requests:
        system, user = request["messages"]
        assert system["role"] == "system" and "untrusted data" in system["content"]
        assert answer_marker not in system["content"] and resume_marker not in system["content"]
        assert user["role"] == "user" and json.loads(user["content"]) == payload


def test_report_compares_only_with_latest_earlier_scored_matching_attempt(client):
    from datetime import UTC, datetime, timedelta

    from app.database import get_db
    from app.main import app
    from app.models.evaluation import FeedbackReport
    from app.models.interview import Interview

    owner, *_ = account(client)
    outsider, *_ = account(client, "Outsider")
    owner_headers = token(owner)
    owner_id = owner.json()["user"]["id"]
    outsider_id = outsider.json()["user"]["id"]
    generator = app.dependency_overrides[get_db]()
    database = next(generator)
    timestamp = datetime(2026, 12, 10, tzinfo=UTC)

    def add(days, *, score=7.0, source="mock", metrics=None, **changes):
        data = {"user_id": owner_id, "role": "Python", "level": "Entry", "difficulty": "Easy",
                "duration": 10, "status": "completed"}
        interview = Interview(**{**data, **changes}, overall=score, completed_at=timestamp + timedelta(days=days))
        database.add(interview)
        database.flush()
        database.add(FeedbackReport(interview_id=interview.id, source=source, summary={
            "metrics": metrics or {}, "strengths": [], "weaknesses": [], "learning_topics": [], "next_steps": [],
        }))
        return interview.id

    try:
        oldest = add(0, score=5)
        matching = add(1, score=6.1, metrics={"technical": 5.5})
        add(2, level="Mid")
        add(3, role="Java")
        add(4, difficulty="Hard")
        add(5, duration=20)
        add(6, source="openai")
        add(7, user_id=outsider_id)
        add(8, score=None)
        reviewed = add(9, score=7.2)
        add(10, score=9)
        database.commit()
    finally:
        generator.close()

    response = client.get("/reports/" + reviewed, headers=owner_headers)
    assert response.status_code == 200
    previous = response.json()["previous_attempt"]
    assert previous["id"] == matching
    assert previous["overall"] == 6.1 and previous["metrics"]["technical"] == 5.5
    assert client.get("/reports/" + oldest, headers=owner_headers).json()["previous_attempt"] is None
    assert client.get("/reports/" + reviewed, headers=token(outsider)).status_code == 404
