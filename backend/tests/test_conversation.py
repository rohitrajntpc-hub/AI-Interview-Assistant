from app.ai.conversation import (
    OPENERS,
    intent,
    memory,
    next_reply,
    opener,
    side_reply,
    spoken,
)
from app.core.personas import PERSONAS


def test_spoken_guardrails_and_variety():
    persona = PERSONAS["maya"]
    transcript = []
    for _ in range(35):
        text = opener(transcript, persona)
        assert not transcript or transcript[-1]["spoken_text"] != text
        transcript.append({"speaker": "interviewer", "spoken_text": text})
    assert len({turn["spoken_text"] for turn in transcript}) >= len(OPENERS) - 1
    cleaned = spoken("Certainly! As an AI language model, I'd be happy to. Great answer! 8/10. **Next question** 😀")
    assert cleaned == "Next question."
    assert spoken("Your score was 8/10. Let's keep going.") == "Let's keep going."
    assert len(spoken("word " * 60).split()) == 40
    assert sum(len(item.encode()) for item in memory([{"kind": "answer", "text": "汉" * 200}] * 10, 30)) <= 30


def test_intent_and_coaching_scenarios():
    expected = {
        "are you a real person?": "disclosure", "repeat that": "repeat", "skip this question": "skip",
        "can we take a break?": "pause", "can you explain that?": "clarification", "I'm a little nervous": "encouragement",
        "I don't know": "hint", "yes": "clarification", "": "hint", "tell me a joke": "redirect",
        "Hello": "redirect", "I'm doing well, thanks": "redirect", "I used FastAPI to help the team": "answer", "technical " * 800: "answer",
    }
    assert {text: intent(text) for text in expected} == expected
    hint = side_reply("hint", PERSONAS["maya"], "Explain a trade-off.")
    assert hint != side_reply("hint", PERSONAS["daniel"], "Explain a trade-off.")
    next_question = {"prompt": "Tell me about a project you worked on.", "category": "project", "is_follow_up": False}
    persona = PERSONAS["alex"]
    answer = "I measured API latency and reduced it by caching the report."
    label, text = next_reply(persona, [], answer, 8.5, next_question, "technical")
    assert label == "praise" and "measured API latency" in text and len(text.split()) <= 40
    assert next_reply(persona, [], "I felt nervous", 4, next_question, "technical")[0] == "encouragement"


def test_transcript_pause_skip_and_legacy_contract(client):
    from uuid import uuid4

    from test_auth import account, token
    from test_live import SETUP

    registered, *_ = account(client)
    headers = token(registered)
    row = client.post("/interviews/create", headers=headers, json={**SETUP, "interviewer_persona_id": "sofia"}).json()
    url = "/interviews/" + row["id"]
    started = client.post(url + "/start", headers=headers).json()
    assert "Sofia, your AI interviewer" in started["conversation"][0]["spoken_text"]
    original = started["current_question"]["id"]

    def turn(message, question=original, turn_id=None):
        return client.post(url + "/answer", headers=headers, json={
            "text": message, "question_id": question, "turn_id": str(turn_id or uuid4()),
        })

    assert turn("are you a real person?").json()["conversation"][-1]["kind"] == "disclosure"
    assert turn("repeat that").json()["conversation"][-1]["kind"] == "repeat"
    paused = turn("can we take a break?").json()
    assert paused["paused_at"] and paused["answered_questions"] == 0
    assert turn("I built an accessibility checker for the company.").status_code == 409
    assert turn("resume interview").json()["paused_at"] is None
    resumed = client.get(url, headers=headers).json()
    assert resumed["current_question"]["id"] == original
    assert resumed["interviewer_persona_id"] == "sofia"
    assert turn("I don't know").json()["conversation"][-1]["kind"] == "hint"

    unique = uuid4()
    first = turn("skip this question", turn_id=unique).json()
    duplicate = turn("skip this question", turn_id=unique).json()
    assert duplicate == first and first["answered_questions"] == 0
    assert first["current_question"]["id"] != original
    assert first["conversation"][-1]["kind"] == "skip"
    assert turn("x" * 10000, first["current_question"]["id"]).status_code == 422
    finished = client.post(url + "/complete", headers=headers).json()
    assert finished["conversation"][-1]["kind"] == "closing"
    assert all("overall" not in message for message in finished["conversation"])
    assert turn("I built a queue and monitored its latency.", first["current_question"]["id"]).status_code == 409
