import json
from datetime import timedelta
from uuid import uuid4

from test_auth import account, token

from app.database import get_db
from app.main import app
from app.models.live import InterviewSession
from app.services.auth import now

SETUP = {"role": "Backend", "level": "Mid", "difficulty": "Hard", "duration": 10}


def create(client, headers):
    response = client.post("/interviews/create", headers=headers, json=SETUP)
    assert response.status_code == 201, response.text
    return "/interviews/" + response.json()["id"]


def submit(client, url, headers, question, text="I would test the happy path and failure cases."):
    return client.post(url + "/answer", headers=headers, json={"question_id": question["id"], "text": text})


def test_plan_resume_follow_up_and_completion(client):
    owner, *_ = account(client)
    intruder, *_ = account(client, "Other")
    headers = token(owner)
    url = create(client, headers)
    preview = client.post("/ai/generate-questions", headers=headers, json=SETUP)
    assert preview.status_code == 200, preview.text
    assert preview.json()["source"] == "mock"
    assert [item["category"] for item in preview.json()["questions"]] == ["intro", "technical", "project", "behavioral"]
    assert client.post(url + "/start", headers=token(intruder)).status_code == 404
    first = client.post(url + "/start", headers=headers)
    assert first.status_code == 200, first.text
    intro = first.json()["current_question"]
    assert intro["category"] == "intro"
    assert first.json()["ends_at"]
    assert client.get(url, headers=headers).json()["current_question"] == intro
    assert client.post(url + "/start", headers=headers).json()["current_question"] == intro
    second = submit(client, url, headers, intro)
    assert second.status_code == 200, second.text
    technical = second.json()["current_question"]
    assert technical["category"] == "technical"
    duplicate = submit(client, url, headers, intro)
    assert duplicate.json()["current_question"] == technical
    follow = submit(client, url, headers, technical)
    assert follow.status_code == 200, follow.text
    question = follow.json()["current_question"]
    assert question["is_follow_up"]
    assert "test the happy path" in question["prompt"]
    assert follow.json()["answered_questions"] == 2
    assert submit(client, url, token(intruder), question).status_code == 404
    complete = client.post(url + "/complete", headers=headers)
    assert complete.status_code == 200, complete.text
    assert complete.json()["status"] == "completed"
    assert complete.json()["phase"] == "final_report"
    assert client.post(url + "/complete", headers=headers).json()["completed_at"] == complete.json()["completed_at"]


def test_timer_and_question_cap(client, monkeypatch):
    from app.core import settings

    monkeypatch.setattr(settings, "max_questions", 2)
    user, *_ = account(client)
    headers = token(user)
    url = create(client, headers)
    assert client.post(url + "/complete", headers=headers).status_code == 409
    one = client.post(url + "/start", headers=headers).json()
    assert one["planned_questions"] == 2
    two = submit(client, url, headers, one["current_question"]).json()
    assert two["current_question"]["position"] == 2
    last = submit(client, url, headers, two["current_question"])
    assert last.status_code == 200, last.text
    assert last.json()["status"] == "completed"
    assert last.json()["answered_questions"] == 2

    expired = create(client, headers)
    question = client.post(expired + "/start", headers=headers).json()["current_question"]
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        row = db.get(InterviewSession, expired.split("/")[-1])
        row.started_at = now() - timedelta(minutes=30)
        db.commit()
    finally:
        generator.close()
    late = submit(client, expired, headers, question)
    assert late.status_code == 409
    assert "Time is up" in late.json()["detail"]
    assert client.post(expired + "/complete", headers=headers).status_code == 200


def test_provider_failure_preserves_ready_state_and_budget(client, monkeypatch):
    from fastapi import HTTPException

    from app.ai.provider import MockProvider, get_provider
    from app.core import settings

    class TemporaryFailure(MockProvider):
        source = "openai"
        calls = 0

        def generate(self, schema, instructions, payload, *, fallback, max_output=800, charge=None):
            self.calls += 1
            charge(4000)
            if self.calls == 1:
                raise HTTPException(503, "The AI provider timed out. Try again.")
            return schema.model_validate(fallback())

    provider = TemporaryFailure()
    monkeypatch.setattr(settings, "max_ai_tokens", 9000)
    app.dependency_overrides[get_provider] = lambda: provider
    user, *_ = account(client)
    headers = token(user)
    url = create(client, headers)
    try:
        outage = client.post(url + "/start", headers=headers)
        assert outage.status_code == 503
        pending = client.get(url, headers=headers).json()
        assert pending["status"] == "ready" and pending["current_question"] is None
        retried = client.post(url + "/start", headers=headers)
        assert retried.status_code == 200, retried.text
        active = retried.json()
        assert active["source"] == "openai"
        blocked = submit(client, url, headers, active["current_question"])
        assert blocked.status_code == 409
        assert "budget" in blocked.json()["detail"]
        assert client.get(url, headers=headers).json()["answered_questions"] == 0
        assert client.post(url + "/complete", headers=headers).status_code == 200
    finally:
        app.dependency_overrides.pop(get_provider, None)


def test_sentence_stream_and_json_retry_share_one_saved_turn(client):
    owner, *_ = account(client)
    outsider, *_ = account(client, "Other")
    headers = token(owner)
    url = create(client, headers)
    question = client.post(url + "/start", headers=headers).json()["current_question"]
    path = url + "/answer"
    payload = {"question_id": question["id"], "turn_id": str(uuid4()), "text": "I built and tested an import job."}
    stream_headers = {**headers, "Accept": "text/event-stream"}
    forbidden = client.post(path, headers={**token(outsider), "Accept": "text/event-stream"}, json=payload)
    assert forbidden.status_code == 404
    streamed = client.post(path, headers=stream_headers, json=payload)
    assert streamed.status_code == 200 and streamed.headers["content-type"].startswith("text/event-stream")
    assert "no-store" in streamed.headers["cache-control"]
    events = [(name.removeprefix("event: "), json.loads(data.removeprefix("data: ")))
              for name, data in (frame.splitlines() for frame in streamed.text.strip().split("\n\n"))]
    assert events[0] == ("working", {})
    assert events[-1][0] == "complete"
    detail = events[-1][1]
    assert detail["answered_questions"] == 1
    sentences = [data for name, data in events if name == "sentence"]
    assert " ".join(sentences) == detail["conversation"][-1]["spoken_text"]
    assert detail["conversation"][-2]["id"] == payload["turn_id"]
    fallback = client.post(path, headers=headers, json=payload)
    assert fallback.json() == detail
    stale = client.post(path, headers=stream_headers, json={
        **payload, "turn_id": str(uuid4()), "text": "Another answer to a previous question.",
    })
    assert "event: error" in stale.text and '"status": 409' in stale.text and "event: complete" not in stale.text
