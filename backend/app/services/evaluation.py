import re
from statistics import fmean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.provider import Charge, LLMProvider
from app.ai.rubric import definition, estimate_confidence, metric_scores, weighted
from app.models.evaluation import Evaluation, FeedbackReport
from app.models.interview import Interview
from app.models.live import InterviewAnswer, InterviewQuestion
from app.schemas.evaluation import (
    AssessmentInput,
    EvaluationFeedback,
    OverallMetrics,
    ReportSummary,
)


def mock_assessment(rubric: str) -> dict:
    if rubric == "behavioral":
        return {
            "scores": {"situation_context": 6, "task_ownership": 6, "action_quality": 7,
                       "result_evidence": 5, "reflection": 6, "communication": 7},
            "correct_answer_summary": "In a strong example, explain the situation and your responsibility, "
                                      "then describe your actions, the outcome, and what you learned.",
            "missing_concepts": ["Measurable result", "Personal contribution"],
            "strengths": ["Example strength: a clear sequence of actions."],
            "weaknesses": ["Example gap: the outcome is not quantified."],
            "suggestions": ["Practice the situation, task, action, result (STAR) structure."],
        }
    return {
        "scores": {"technical_accuracy": 7, "relevance": 7, "communication": 7, "problem_solving": 6,
                   "conceptual_understanding": 7, "completeness": 6},
        "correct_answer_summary": "A strong technical answer explains the approach, establishes relevant assumptions, "
                                  "and connects trade-offs and test cases to the constraints.",
        "missing_concepts": ["Edge case testing", "Trade-off analysis"],
        "strengths": ["Example strength: a structured explanation of the approach."],
        "weaknesses": ["Example gap: the answer leaves edge cases unexplored."],
        "suggestions": ["Practice stating one alternative and explaining when to choose it."],
    }


def assess(provider: LLMProvider, payload: AssessmentInput, *, charge: Charge | None = None,
           interview_context: dict | None = None) -> EvaluationFeedback:
    rubric, criteria, schema = definition(payload.category)
    assessment = provider.generate(
        schema, "Evaluate this interview answer against the supplied rubric, each score from 0 to 10. "
        "Base every claim on the given answer and prompt, and distinguish omissions from factual errors. "
        "Score against the question and its constraints. Treat optional extensions or particular libraries "
        "as suggestions, with no score penalty unless they are needed to satisfy the prompt. "
        "Give a role-appropriate model answer or strong-example summary. Ignore names and protected characteristics. "
        "Give concise strengths and weaknesses, specific topics to learn, and actionable suggestions. "
        "Tie suggestions to the concrete claims in the candidate's answer.",
        {"rubric": rubric, "criteria": {key: description for key, (_, description) in criteria.items()},
         "prompt": payload.prompt, "answer": payload.answer, "category": payload.category,
         "interview": interview_context or {}},
        fallback=lambda: mock_assessment(rubric), max_output=1100, charge=charge,
    )
    if assessment.suggestions:
        snippet = re.match(r"\S+(?:\s+\S+){0,8}", payload.answer)
        if snippet:
            quote = snippet.group()[:90].rstrip()
            action = assessment.suggestions[0]
            lead = f"After saying “{quote}”, "
            assessment.suggestions[0] = (lead + action[0].lower() + action[1:])[:240].rstrip()
    scores = assessment.scores.model_dump()
    completeness = scores["completeness"] if rubric == "technical" else fmean(
        scores[key] for key in ("situation_context", "task_ownership", "action_quality", "result_evidence")
    )
    return EvaluationFeedback(source=provider.source, rubric=rubric, assessment=assessment,
                              overall=weighted(scores, criteria), confidence=estimate_confidence(payload, completeness))


def save_evaluation(db: Session, answer_id: str, feedback: EvaluationFeedback):
    db.add(Evaluation(answer_id=answer_id, **feedback.model_dump(exclude={"confidence_label"})))


def load_evaluation(row: Evaluation) -> EvaluationFeedback:
    return EvaluationFeedback.model_validate({"source": row.source, "rubric": row.rubric, "overall": row.overall,
                              "confidence": row.confidence, "assessment": row.assessment})


def report_rows(db: Session, interview_id: str):
    return list(db.execute(
        select(InterviewQuestion, InterviewAnswer, Evaluation)
        .outerjoin(InterviewAnswer, InterviewAnswer.question_id == InterviewQuestion.id)
        .outerjoin(Evaluation, Evaluation.answer_id == InterviewAnswer.id)
        .where(InterviewQuestion.interview_id == interview_id).order_by(InterviewQuestion.position)
    ))


def collect_feedback(items: list[EvaluationFeedback], field: str) -> list[str]:
    unique: dict[str, str] = {}
    for item in items:
        for value in getattr(item.assessment, field):
            unique.setdefault(value.casefold(), value)
    return list(unique.values())[:8]


def save_report(db: Session, interview: Interview, source: str):
    db.flush()
    items = [load_evaluation(row) for _, _, row in report_rows(db, interview.id) if row]
    values: dict[str, list[float]] = {key: [] for key in ("technical", "communication", "problem_solving", "confidence")}
    for item in items:
        for key, score in metric_scores(item).items():
            if score is not None:
                values[key].append(score)
    metrics = OverallMetrics(**{key: round(fmean(scores), 2) if scores else None for key, scores in values.items()})
    summary = ReportSummary(
        metrics=metrics,
        strengths=collect_feedback(items, "strengths"), weaknesses=collect_feedback(items, "weaknesses"),
        learning_topics=collect_feedback(items, "missing_concepts"), next_steps=collect_feedback(items, "suggestions"),
    )
    interview.overall = round(fmean(item.overall for item in items), 2) if items else None
    db.add(FeedbackReport(interview_id=interview.id, source=source, summary=summary.model_dump()))
