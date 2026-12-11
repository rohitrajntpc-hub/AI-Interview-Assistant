from test_auth import account, token
from test_live import SETUP, submit

from app.ai.provider import MockProvider
from app.ai.questions import build_plan
from app.core.personas import PERSONAS


def test_validates_and_persists_persona_and_settings(client):
    owner, *_ = account(client)
    headers = token(owner)
    assert client.post("/interviews/create", headers=headers,
                       json={**SETUP, "interviewer_persona_id": "UNKNOWN"}).status_code == 422
    assert client.patch("/auth/me", headers=headers, json={"voice_rate": 3}).status_code == 422
    settings = {"default_interviewer_persona": "sofia", "voice_rate": 1.25, "voice_pitch": 0.8, "voice_muted": True}
    saved = client.patch("/auth/me", headers=headers, json=settings)
    assert saved.status_code == 200, saved.text
    assert {key: client.get("/auth/me", headers=headers).json()[key] for key in settings} == settings
    for choice, expected in [(None, "sofia"), ("alex", "alex"), ("random", None)]:
        payload = {**SETUP, **({"interviewer_persona_id": choice} if choice else {})}
        row = client.post("/interviews/create", headers=headers, json=payload)
        assert row.status_code == 201, row.text
        selected = row.json()["interviewer_persona_id"]
        assert selected == expected if expected else selected in PERSONAS
        url = "/interviews/" + row.json()["id"]
        active = client.post(url + "/start", headers=headers)
        assert active.status_code == 200, active.text
        assert PERSONAS[selected].name in active.json()["current_question"]["prompt"]
        assert client.get(url, headers=headers).json()["interviewer_persona_id"] == selected


def test_persona_enters_interviewer_prompt():
    class InspectingProvider(MockProvider):
        def generate(self, schema, instructions, payload, *, fallback, max_output=800, charge=None):
            assert "Daniel" in instructions
            assert "direct and concise" in instructions
            return schema.model_validate(fallback())

    plan = build_plan(InspectingProvider(), {**SETUP, "resume": {}, "interviewer_persona_id": "daniel"}, 6)
    assert "Daniel" in plan[0]["prompt"]


def test_same_answer_same_mock_score_across_personas(client):
    user, *_ = account(client)
    headers = token(user)
    outcomes = []
    for persona in ("maya", "daniel"):
        response = client.post("/interviews/create", headers=headers, json={**SETUP, "interviewer_persona_id": persona})
        id_ = response.json()["id"]
        url = "/interviews/" + id_
        question = client.post(url + "/start", headers=headers).json()["current_question"]
        assert submit(client, url, headers, question, "I led a team that added integration tests.").status_code == 200
        assert client.post(url + "/complete", headers=headers).status_code == 200
        report = client.get("/reports/" + id_, headers=headers).json()
        outcomes.append(report["questions"][0]["evaluation"]["overall"])
    assert outcomes[0] == outcomes[1]
