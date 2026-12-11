from app.ai.provider import MockProvider
from app.ai.questions import adaptive_difficulty, build_follow_up, build_plan
from app.core.personas import PERSONAS
from app.schemas.evaluation import AssessmentInput
from app.services.evaluation import assess

PROFILE = {"role": "Python", "level": "Mid", "difficulty": "Medium", "duration": 45,
           "resume": {}, "interviewer_persona_id": "sofia"}


def test_followups_adapt_to_score_and_missing_concept():
    assert adaptive_difficulty("Medium", 4) == "Easy"
    assert adaptive_difficulty("Medium", 9) == "Hard"
    assert adaptive_difficulty("Hard", 9) == "Hard"
    assert adaptive_difficulty("Easy", 4) == "Easy"
    answer = {"prompt": "Explain your strategy for testing a parser.", "category": "technical",
              "answer": "I use input validation to handle malformed data.", "missing_concept": "Boundary conditions"}
    easy = build_follow_up(MockProvider(), PROFILE, {**answer, "score": 4}, lambda _: None)
    hard = build_follow_up(MockProvider(), PROFILE, {**answer, "score": 9}, lambda _: None)
    assert easy["prompt"].startswith("You noted")
    assert "small example" in easy["prompt"]
    assert "trade-off" in hard["prompt"]
    assert "Boundary conditions" in easy["prompt"] and "Boundary conditions" in hard["prompt"]


def test_follow_up_provider_only_receives_the_adjusted_difficulty():
    class InspectingProvider(MockProvider):
        def generate(self, schema, instructions, payload, **options):
            assert payload["follow_up_difficulty"] == "Hard"
            assert "score" not in payload["previous"]
            return super().generate(schema, instructions, payload, **options)

    previous = {"prompt": "Explain how you verified the parser.", "category": "technical",
                "answer": "I validated edge cases and tested the recovery path.", "score": 9}
    assert build_follow_up(InspectingProvider(), PROFILE, previous, lambda _: None)["is_follow_up"]


def test_long_plan_has_distinct_topics_and_named_intro():
    plan = build_plan(MockProvider(), PROFILE, 12)
    assert len({item["prompt"] for item in plan}) == len(plan)
    assert PERSONAS["sofia"].name in plan[0]["prompt"]
    technical = [item["prompt"] for item in plan if item["category"] == "technical"]
    assert len(technical) == 2
    assert technical[0].startswith("Please explain")
    assert sum("iterators" in prompt for prompt in technical) == 1


def test_feedback_quotes_actual_answer_and_recommends_topics():
    answer = "My approach uses explicit transaction boundaries and verifies retries."
    result = assess(MockProvider(), AssessmentInput(
        category="technical", prompt="How would you make these writes consistent?", answer=answer,
    ))
    assert "“My approach uses explicit" in result.assessment.suggestions[0]
    assert result.assessment.missing_concepts
    assert result.overall == 6.7


def test_local_interview_avoids_optional_sdk_codec(client, monkeypatch):
    from importlib import import_module
    from importlib.util import find_spec

    from langsmith._internal import _orjson
    from test_auth import account, token
    from test_live import SETUP

    def reject(*args, **kwargs):
        raise AssertionError("Unexpected use of the transitive SDK JSON codec")

    codecs = [_orjson, *(import_module(name) for name in ("orjson", "meteorjson") if find_spec(name))]
    for module in codecs:
        for method in ("dumps", "loads"):
            monkeypatch.setattr(module, method, reject)
    owner, *_ = account(client)
    headers = token(owner)
    row = client.post("/interviews/create", headers=headers, json=SETUP).json()
    url = "/interviews/" + row["id"]
    started = client.post(url + "/start", headers=headers)
    assert started.status_code == 200
    question_id = started.json()["current_question"]["id"]
    answer = {"question_id": question_id, "text": "I wrote regression tests for our import job."}
    assert client.post(url + "/answer", headers=headers, json=answer).status_code == 200
    assert client.post(url + "/complete", headers=headers).status_code == 200
    assert client.get("/reports/" + row["id"], headers=headers).status_code == 200
