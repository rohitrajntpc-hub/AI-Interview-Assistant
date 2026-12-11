from test_auth import account, token

from app.database import get_db
from app.main import app
from app.models.interview import Interview
from app.models.live import InterviewSession


def test_dashboard_history_and_ownership(client, monkeypatch):
    first, *_ = account(client)
    second, *_ = account(client, "Other")
    first_id = first.json()["user"]["id"]
    first_header, second_header = token(first), token(second)
    assert client.get("/dashboard", headers=first_header).json() == {
        "source": "mock", "total": 0, "completed": 0, "active": 0, "average_score": None, "recent": [], "trend": [],
    }
    override = app.dependency_overrides[get_db]
    generator = override()
    db = next(generator)
    try:
        session = Interview(user_id=first_id, role="Python", level="Entry", difficulty="Easy", duration=15,
                            status="completed", overall=7.0)
        db.add(session)
        db.commit()
        session_id = session.id
        db.add(InterviewSession(interview_id=session_id, source="mock"))
        db.commit()
    finally:
        generator.close()
    assert client.get("/dashboard", headers=first_header).json()["average_score"] == 7
    assert client.get("/dashboard", headers=second_header).json()["total"] == 0
    from app.core import settings
    with monkeypatch.context() as patch:
        patch.setattr(settings, "ai_mode", "openai")
        dashboard = client.get("/dashboard", headers=first_header).json()
        assert dashboard["source"] == "openai"
        assert dashboard["average_score"] is None and not dashboard["trend"]
    assert len(client.get("/interviews?search=py&status=completed", headers=first_header).json()) == 1
    assert client.get("/interviews?role=Java", headers=first_header).json() == []
    assert client.get(f"/interviews/{session_id}", headers=second_header).status_code == 404
    assert client.get(f"/interviews/{session_id}", headers=first_header).status_code == 200
    assert client.request("DELETE", "/auth/me", headers=first_header, json={"password": "wrong-password"}).status_code == 400
    assert client.request("DELETE", "/auth/me", headers=first_header, json={"password": "long-test-password"}).status_code == 204
    assert client.get("/interviews", headers=first_header).status_code == 401
