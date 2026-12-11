from dataclasses import dataclass
from secrets import choice
from typing import Literal

PersonaId = Literal["maya", "sofia", "alex", "daniel"]
PersonaPreference = Literal["random", "maya", "sofia", "alex", "daniel"]
Gender = Literal["female", "male"]
Style = Literal["friendly", "formal", "strict"]
DEFAULT_PERSONA: PersonaId = "maya"


@dataclass(frozen=True)
class Persona:
    id: PersonaId
    name: str
    gender: Gender
    bio: str
    style: Style
    avatar_id: str


PERSONAS: dict[PersonaId, Persona] = {
    "maya": Persona("maya", "Maya", "female", "Supportive and conversational, with room to explain your thinking.",
                    "friendly", "orchid"),
    "sofia": Persona("sofia", "Sofia", "female", "Structured and precise, with focused professional questions.",
                     "formal", "teal"),
    "alex": Persona("alex", "Alex", "male", "Calm and encouraging, with a practical approach to problems.",
                    "friendly", "blue"),
    "daniel": Persona("daniel", "Daniel", "male", "Direct and challenging, with concise questions about trade-offs.",
                      "strict", "amber"),
}

STYLE_GUIDANCE: dict[Style, str] = {
    "friendly": "Use a warm, conversational tone and plain language.",
    "formal": "Use a professional, structured tone and precise wording.",
    "strict": "Be direct and concise. Maintain a respectful, neutral tone.",
}


def choose_persona(requested: PersonaPreference | None, preference: PersonaPreference) -> PersonaId:
    selected = requested or preference
    return choice(tuple(PERSONAS)) if selected == "random" else selected


def find_persona(value: object) -> Persona:
    return next((persona for persona in PERSONAS.values() if persona.id == value), PERSONAS[DEFAULT_PERSONA])


def introduction(persona: Persona) -> str:
    greetings: dict[Style, str] = {
        "friendly": f"Hi, I’m {persona.name}, your AI interviewer. I’m glad you’re here.",
        "formal": f"Welcome. I’m {persona.name}, and I’ll conduct your interview today.",
        "strict": f"I’m {persona.name}, your AI interviewer. Let’s begin.",
    }
    return greetings[persona.style] + " To start, tell me about yourself and what drew you to this role."


def closing(persona: Persona) -> str:
    return f"Thanks for practicing with me. I’m {persona.name}, and your feedback report is ready."
