import re
from typing import Literal

from app.core.personas import Persona

ReplyKind = Literal["question", "follow_up", "transition", "praise", "encouragement", "clarification",
                    "hint", "disclosure", "repeat", "pause", "resume", "skip", "redirect", "closing", "answer"]

OPENERS = ("Got it.", "Okay.", "I see.", "Mm-hm.", "Understood.", "Interesting.",
           "Right.", "Alright.", "Okay, I follow.", "Thanks for walking me through that.",
           "That helps.", "I’m with you.")
BANNED = re.compile(r"\b(?:as an ai language model|certainly|i['’]d be happy to|great answer)\b[!.,:]?", re.I)
SCORE = re.compile(r"\b(?:(?:your\s+|the\s+|overall\s+)?score(?:d)?(?:\s+(?:is|was|of))?\s*[:=]?\s*)?\d+(?:[.,]\d+)?\s*(?:/\s*10\b|out of ten\b|out of 10\b)", re.I)
IDENTITY_CLAIM = re.compile(r"\b(?:i(?:['’]m| am)\s+(?:(?:a|an)\s+)?(?:real person|human(?: interviewer)?)|i(?:['’]ve| have) interviewed\b)", re.I)
SYMBOLS = re.compile(r"[\U0001f000-\U0001faff\u2600-\u27bf\ufe0f\u200d]")
SECTIONS = {"technical": "the technical side", "project": "your project experience", "behavioral": "a behavioral question",
            "dsa": "data structures", "situational": "a scenario", "hr": "what you’re looking for"}
VAGUE = re.compile(r"^(?:i\s+)?(?:don['’]?t know|have no idea|am not sure|['’]m not sure|not sure|no idea|idk)[.!? ]*$", re.I)
NERVOUS = re.compile(r"\b(?:nervous|anxious|worried|panick(?:ed|ing))\b", re.I)


def spoken(text: str, limit: int = 40) -> str:
    text = re.sub(r"\x60{3}[\s\S]*?\x60{3}", "I’ve put the code on screen.", text)
    text = re.sub(r"(?m)^\s*(?:\d+[.)]|[-*+>#]+)\s+", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = SYMBOLS.sub("", SCORE.sub("", BANNED.sub("", text)))
    text = IDENTITY_CLAIM.sub("I’m your AI interviewer", text)
    text = re.sub(r"[*_~#\x60|<>]+", "", text)
    text = " ".join(text.split()).strip(" .,:;–—")
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text, maxsplit=3)
    text = " ".join(sentences[:3])
    words = text.split()
    if len(words) > limit:
        return " ".join(words[:limit]).rstrip(",;:.!?") + ("?" if text.endswith("?") else ".")
    return text if text.endswith(("?", "!", ".")) else text + "."


def intent(text: str) -> ReplyKind:
    plain = " ".join(text.casefold().replace("’", "'").split()).strip(" ?!.,")
    if not plain:
        return "hint"
    if re.search(r"\b(?:are you (?:actually )?(?:real|human|an ai|a bot|a (?:real )?(?:person|human))|am i (?:talking|speaking) to (?:a |an )?(?:human|ai|person))\b", plain):
        return "disclosure"
    if re.fullmatch(r"(?:(?:can|could|would) you (?:please )?)?(?:repeat(?: (?:that|it|the question))?|say (?:that|it) again)(?: please)?", plain):
        return "repeat"
    if re.fullmatch(r"(?:(?:can|could|would) you (?:please )?)?(?:explain (?:that|it|the question)|rephrase(?: (?:that|it|the question))?|clarify(?: (?:that|it|the question))?|give me a hint)(?: please)?", plain):
        return "clarification"
    if re.fullmatch(r"(?:(?:can|could|may) (?:i|we) )?(?:skip(?: (?:it|this|that|the question|this question))?|pass)(?: please)?", plain):
        return "skip"
    if re.fullmatch(r"(?:(?:can|could|may) (?:i|we) )?(?:take (?:a |a short )?break|pause(?: the interview)?|give me a minute)(?: please)?", plain):
        return "pause"
    if plain in {"resume", "continue", "let's continue", "i'm ready", "ready to continue", "resume interview"}:
        return "resume"
    if plain in {"hi", "hello", "hey", "good morning", "good afternoon", "good evening", "how are you", "tell me a joke", "knock knock"}:
        return "redirect"
    if re.fullmatch(r"(?:(?:i(?:'m| am)(?: doing)?|doing) )?(?:fine|well|good|great)(?:,? (?:thanks|thank you))", plain):
        return "redirect"
    if VAGUE.fullmatch(plain):
        return "hint"
    if NERVOUS.search(plain) and len(plain.split()) <= 8:
        return "encouragement"
    if len(plain.split()) == 1:
        return "clarification"
    return "answer"


def opener(previous: list[dict], persona: Persona) -> str:
    stated = [item["spoken_text"] for item in previous if item["speaker"] == "interviewer"]
    last = next((i for i in range(len(OPENERS)) if stated and stated[-1].startswith(OPENERS[i])), -1)
    index = (len(stated) + sum(ord(char) for char in persona.id)) % len(OPENERS)
    return OPENERS[(index + 1) % len(OPENERS)] if index == last else OPENERS[index]


def memory(previous: list[dict], max_bytes: int = 560) -> list[str]:
    answers = [item["text"] for item in previous if item["kind"] == "answer"]
    recent = answers if len(answers) <= 4 else [answers[0], *answers[-3:]]
    result = []
    for answer in recent:
        excerpt = spoken(answer, 18).encode()
        if not excerpt:
            continue
        capped = excerpt[:min(max_bytes, 125)].decode(errors="ignore")
        if capped:
            result.append(capped)
        max_bytes -= len(capped.encode())
        if max_bytes <= 0:
            break
    return result


def side_reply(kind: ReplyKind, persona: Persona, question: str) -> str:
    messages: dict[ReplyKind, str] = {
        "disclosure": f"I’m {persona.name}, your AI interviewer. I can still help you practice.",
        "repeat": "Of course, let me repeat that.",
        "clarification": "Try one concrete example. Tell me what you did and why.",
        "hint": "That’s okay. Start with one thing you’d try, or say skip.",
        "encouragement": "It’s okay to feel nervous. Take your time and start with one example.",
        "pause": "Of course. Take a breather. I’ll be here when you’re ready.",
        "resume": "Welcome back. Let’s pick up where we left off.",
        "redirect": "Good to hear from you. Let’s come back to the interview.",
    }
    hints = {
        "formal": "Take a moment. Start with a single example or ask to skip.",
        "strict": "Pick one first step. We can skip if you’re stuck.",
    }
    if kind == "hint":
        return hints.get(persona.style, messages["hint"])
    if kind == "redirect" and ", your AI interviewer." in question and "To start," in question:
        question = question.split("To start,", 1)[1].strip()
        question = question[0].upper() + question[1:] if question else ""
    text = messages.get(kind, "")
    question_words = 40 - len(text.split())
    return f"{text} {spoken(question, question_words)}".strip() if kind in {"repeat", "resume", "redirect"} else text


def next_reply(persona: Persona, previous: list[dict], answer: str, score: float, next_question: dict,
               current_category: str, skipped: bool = False) -> tuple[ReplyKind, str]:
    question = str(next_question["prompt"])
    category = str(next_question["category"])
    if skipped:
        kind: ReplyKind = "skip"
        lead = "No problem. Let’s go to the next question."
    elif next_question["is_follow_up"]:
        kind = "follow_up"
        lead = opener(previous, persona)
    else:
        words = answer.split()
        quote = spoken(" ".join(words[1:7] if words and words[0].casefold() == "i" else words[:6]), 6).rstrip(".!?")
        if score < 5 or NERVOUS.search(answer):
            kind, lead = "encouragement", "Take your time. One concrete example is enough."
        elif quote and (score >= 8 or len(words) >= 24 and re.search(r"\b(?:because|measured|reduced|tested|verified)\b", answer, re.I)):
            kind, lead = "praise", f"Your detail about “{quote}” made your reasoning easier to follow."
        elif category != current_category and category in SECTIONS:
            kind = "transition"
            lead = f"You mentioned “{quote}”. Let’s switch to {SECTIONS[category]}." if quote else f"Let’s switch to {SECTIONS[category]}."
        else:
            kind, lead = "question", f"You mentioned “{quote}”." if quote else opener(previous, persona)
    prefix = " ".join(lead.split())
    return kind, f"{prefix} {spoken(question, 40 - len(prefix.split()))}".strip()
