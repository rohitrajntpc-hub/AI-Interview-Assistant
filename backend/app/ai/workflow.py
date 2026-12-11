import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.ai.provider import Charge, LLMProvider
from app.ai.questions import build_follow_up, build_plan, resume_context


class InterviewState(TypedDict, total=False):
    event: str
    phase: str
    pending: list[dict]
    current: dict | None
    asked: int
    followups: int
    previous: dict
    skip_follow_up: bool
    profile: dict


class Context(TypedDict):
    provider: LLMProvider
    role: str
    interviewer_persona_id: str
    level: str
    difficulty: str
    duration: int
    language: str
    resume: dict | None
    cap: int
    charge: Charge
    asked_prompts: list[str]
    memory_summary: list[str]


def profile_analysis(state: InterviewState, runtime: Runtime[Context]):
    context = runtime.context
    profile: dict = {key: context[key] for key in ("role", "level", "difficulty", "duration", "language")}
    profile["interviewer_persona_id"] = context["interviewer_persona_id"]
    profile["resume"] = resume_context(context["resume"])
    return {"profile": profile, "phase": "profile_analysis"}


def question_generation(state: InterviewState, runtime: Runtime[Context]):
    context = runtime.context
    plan = build_plan(context["provider"], state["profile"], context["cap"], context["charge"])
    return {"pending": plan, "asked": 0, "followups": 0, "phase": "question_generation"}


def next_question(state: InterviewState):
    current, *rest = state["pending"]
    return {"current": current, "pending": rest, "asked": state["asked"] + 1, "phase": "next_question"}


def asking(state: InterviewState):
    return {"phase": "asking"}


def follow_up(state: InterviewState, runtime: Runtime[Context]):
    context = runtime.context
    earlier = context["asked_prompts"] + [item["prompt"] for item in state["pending"]]
    profile = {**state["profile"], "avoid_questions": earlier, "earlier_answer_summary": context["memory_summary"]}
    current = build_follow_up(context["provider"], profile, state["previous"], context["charge"])
    def normalized(prompt: str) -> str:
        return " ".join(re.findall(r"\w+", prompt.casefold()))
    if normalized(current["prompt"]) in {normalized(prompt) for prompt in earlier}:
        return next_question(state)
    return {"current": current, "asked": state["asked"] + 1,
            "followups": state["followups"] + 1, "phase": "follow_up"}


def evaluation(state: InterviewState):
    return {"phase": "evaluation"}


def final_report(state: InterviewState):
    return {"phase": "final_report", "current": None, "pending": []}


def entry(state: InterviewState):
    return "evaluation" if state["event"] == "complete" else "profile_analysis"


def choose_question(state: InterviewState, runtime: Runtime[Context]):
    if state["event"] == "start":
        return "question_generation"
    previous = state["previous"]
    room = state["asked"] + len(state["pending"]) < runtime.context["cap"]
    if (room and state["pending"] and state["followups"] < 2 and not state["skip_follow_up"]
            and not previous["is_follow_up"] and previous["category"] in ("technical", "project")
            and len(previous["answer"].split()) <= 90):
        return "follow_up"
    return "next_question" if state["pending"] else "evaluation"


builder = StateGraph(InterviewState, context_schema=Context)
for node in (profile_analysis, question_generation, next_question, asking, follow_up, evaluation, final_report):
    builder.add_node(node.__name__, node)
builder.add_conditional_edges(START, entry, ["profile_analysis", "evaluation"])
builder.add_conditional_edges("profile_analysis", choose_question,
                              ["question_generation", "follow_up", "next_question", "evaluation"])
builder.add_edge("question_generation", "next_question")
builder.add_edge("next_question", "asking")
builder.add_edge("follow_up", "asking")
builder.add_edge("asking", END)
builder.add_edge("evaluation", "final_report")
builder.add_edge("final_report", END)
workflow = builder.compile()
