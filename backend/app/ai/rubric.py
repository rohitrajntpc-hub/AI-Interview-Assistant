import re
from statistics import fmean

from app.schemas.evaluation import (
    AssessmentInput,
    BehaviorAssessment,
    EvaluationFeedback,
    TechnicalAssessment,
)

TECHNICAL = {
    "technical_accuracy": (0.30, "Correctness of claims, reasoning and any implementation details"),
    "relevance": (0.15, "How directly the answer addresses the question and constraints"),
    "communication": (0.15, "Clarity, structure, precision and explanation of assumptions"),
    "problem_solving": (0.20, "Soundness of the approach, trade-offs and verification"),
    "conceptual_understanding": (0.10, "Understanding of the underlying principles"),
    "completeness": (0.10, "Coverage of the important parts of the question"),
}
BEHAVIORAL = {
    "situation_context": (0.10, "A specific and relevant example with clear context"),
    "task_ownership": (0.15, "Candidate's responsibility and ownership"),
    "action_quality": (0.25, "Concrete actions, judgment, collaboration and trade-offs"),
    "result_evidence": (0.20, "A clear outcome and evidence of impact"),
    "reflection": (0.15, "Learning or constructive reflection appropriate to the prompt"),
    "communication": (0.15, "Clarity, structure and directness"),
}
BEHAVIORAL_CATEGORIES = {"intro", "behavioral", "situational", "hr"}
FILLERS = re.compile(r"\b(?:um+|uh+|erm+|you know|I mean)\b", flags=re.IGNORECASE)
WORDS = re.compile(r"\b[\w'-]+\b")


def definition(category: str):
    if category in BEHAVIORAL_CATEGORIES:
        return "behavioral", BEHAVIORAL, BehaviorAssessment
    return "technical", TECHNICAL, TechnicalAssessment


def weighted(scores: dict, weights: dict) -> float:
    return round(sum(scores[key] * weight for key, (weight, _) in weights.items()), 2)


def estimate_confidence(payload: AssessmentInput, completeness: float) -> float:
    word_count = max(len(WORDS.findall(payload.answer)), 1)
    filler_ratio = len(FILLERS.findall(payload.answer)) / word_count
    filler_component = max(0, 10 - filler_ratio * 85)
    score = 0.7 * completeness + 0.3 * filler_component
    if payload.mode == "voice":
        pause_ratio = payload.pause_seconds / (payload.pause_seconds + word_count / 2.2)
        pause_component = max(0, 10 - 16 * pause_ratio)
        score = 0.7 * completeness + 0.18 * filler_component + 0.12 * pause_component
    return round(score, 2)


def metric_scores(report: EvaluationFeedback) -> dict[str, float | None]:
    scores = report.assessment.scores.model_dump()
    is_technical = report.rubric == "technical"
    return {
        "technical": fmean([scores["technical_accuracy"], scores["conceptual_understanding"]]) if is_technical else None,
        "communication": scores["communication"],
        "problem_solving": scores["problem_solving" if is_technical else "action_quality"],
        "confidence": report.confidence,
    }
