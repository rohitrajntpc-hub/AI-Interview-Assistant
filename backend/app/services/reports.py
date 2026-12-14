from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import settings
from app.core.personas import closing, find_persona
from app.models.evaluation import FeedbackReport
from app.models.interview import Interview
from app.schemas.evaluation import (
    OverallMetrics,
    PreviousAttempt,
    ReportDetail,
    ReportQuestion,
    ReportSummary,
)
from app.schemas.interview import InterviewSummary
from app.schemas.live import Source
from app.services.evaluation import load_evaluation, report_rows
from app.services.history import owned_interview

NAVY = colors.HexColor("#12123A")
VIOLET = colors.HexColor("#593BD2")
MUTED = colors.HexColor("#595470")
LAVENDER = colors.HexColor("#F1EBFD")
METRIC_LABELS = {
    "technical": "Technical", "communication": "Communication",
    "problem_solving": "Problem solving", "confidence": "Confidence (estimated)",
}


def previous_attempt(db: Session, interview: Interview, source: Source) -> PreviousAttempt | None:
    if interview.overall is None or interview.completed_at is None:
        return None
    row = db.execute(
        select(Interview.id, Interview.completed_at, Interview.overall, FeedbackReport.summary)
        .join(FeedbackReport, FeedbackReport.interview_id == Interview.id)
        .where(
            Interview.user_id == interview.user_id,
            Interview.status == "completed",
            Interview.role == interview.role,
            Interview.level == interview.level,
            Interview.difficulty == interview.difficulty,
            Interview.duration == interview.duration,
            Interview.overall.is_not(None),
            Interview.completed_at < interview.completed_at,
            FeedbackReport.source == source,
        )
        .order_by(Interview.completed_at.desc(), Interview.id.desc())
        .limit(1)
    ).one_or_none()
    if row is None:
        return None
    attempt_id, completed_at, overall, summary = row
    return PreviousAttempt(id=attempt_id, completed_at=completed_at, overall=overall,
                           metrics=OverallMetrics.model_validate(summary.get("metrics", {})))


def detail(db: Session, owner_id: str, interview_id: str) -> ReportDetail:
    interview = owned_interview(db, owner_id, interview_id)
    report = db.get(FeedbackReport, interview.id)
    if interview.status != "completed" or report is None:
        raise HTTPException(404, "Feedback report is not available.")
    questions = [
        ReportQuestion(position=q.position, category=q.category, prompt=q.prompt, answer=a.text if a else None,
                       mode=a.mode if a else None, evaluation=load_evaluation(score) if score else None)
        for q, a, score in report_rows(db, interview_id)
    ]
    return ReportDetail(**InterviewSummary.model_validate(interview).model_dump(exclude={"source"}), source=report.source,
                        answered_questions=sum(q.answer is not None for q in questions),
                        closing_message=closing(find_persona(interview.interviewer_persona_id)),
                        summary=ReportSummary.model_validate(report.summary), questions=questions,
                        previous_attempt=previous_attempt(db, interview, report.source))


def score_label(score: float | None) -> str:
    return f"{score:.1f}/10" if score is not None else "Unscored"


def text(value: str) -> str:
    return escape("".join(char for char in value if char in "\n\t" or ord(char) >= 32)).replace("\n", "<br/>")


def write_pdf(path: Path, report: ReportDetail):
    styles = getSampleStyleSheet()
    body = ParagraphStyle("ReportBody", parent=styles["BodyText"], fontName="Helvetica",
                          fontSize=10, leading=15, textColor=NAVY, spaceAfter=7)
    title = ParagraphStyle("ReportTitle", parent=styles["Heading1"], textColor=NAVY,
                           fontSize=26, leading=31, spaceAfter=10)
    section = ParagraphStyle("ReportSection", parent=styles["Heading2"], textColor=VIOLET,
                             fontSize=14, leading=18, spaceBefore=13, spaceAfter=7)
    caption = ParagraphStyle("ReportCaption", parent=body, textColor=MUTED, fontSize=9, leading=13)
    callout = ParagraphStyle("DemoCallout", parent=body, textColor=VIOLET, backColor=LAVENDER,
                             borderPadding=8, spaceBefore=3, spaceAfter=12)
    score_style = ParagraphStyle("Score", parent=body, alignment=TA_RIGHT)
    report_date = report.completed_at.strftime("%d %b %Y") if report.completed_at else ""
    story = [
        Paragraph("Interview Feedback", title),
        Paragraph(text(f"{report.role} · {report.level} · {report.difficulty} · {report_date}"), caption),
    ]
    if report.source == "mock":
        story.append(Paragraph("Demo mode - not real AI evaluation", callout))
    story.extend([
        Paragraph("Performance overview", section),
        Paragraph(f"<b>Overall</b> {score_label(report.overall)} · {report.answered_questions} answers submitted", body),
    ])
    data = [[Paragraph(label, body), Paragraph(score_label(getattr(report.summary.metrics, key)), score_style)]
            for key, label in METRIC_LABELS.items()]
    scores = Table(data, colWidths=[3.7 * inch, 2.55 * inch], hAlign="LEFT")
    scores.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LAVENDER), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.extend([scores, Spacer(1, 6)])
    if not report.answered_questions:
        story.append(Paragraph("No answers were submitted for scoring.", body))
    for title_text, items in (
        ("Strengths", report.summary.strengths), ("Areas to improve", report.summary.weaknesses),
        ("Learning topics", report.summary.learning_topics), ("Next steps", report.summary.next_steps),
    ):
        if items:
            story.append(Paragraph(title_text, section))
            story.extend(Paragraph(text(item), body, bulletText="•") for item in items)

    if report.questions:
        story.append(Paragraph("Question-by-question feedback", section))
    for question in report.questions:
        story.append(Paragraph(text(f"Question {question.position} · {question.category.capitalize()}"), section))
        story.append(Paragraph(text(question.prompt), body))
        story.append(Paragraph("<b>Candidate answer</b> " + text(question.answer or "No answer submitted."), body))
        if question.evaluation:
            item = question.evaluation
            story.append(Paragraph(f"<b>Score</b> {score_label(item.overall)} · {item.rubric.capitalize()} rubric", body))
            for criterion, value in item.assessment.scores.model_dump().items():
                story.append(Paragraph(text(f"{criterion.replace('_', ' ').capitalize()} {score_label(value)}"), caption))
            story.append(Paragraph("<b>Suggested answer</b> " + text(item.assessment.correct_answer_summary), body))
            for label, values in (
                ("Strengths", item.assessment.strengths), ("Weaknesses", item.assessment.weaknesses),
                ("Missing concepts", item.assessment.missing_concepts), ("Suggestions", item.assessment.suggestions),
            ):
                if values:
                    story.append(Paragraph(f"<b>{label}</b> " + text(" · ".join(values)), body))

    def page_footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(.75 * inch, .53 * inch, "InterviewAI")
        canvas.drawRightString(doc.pagesize[0] - .75 * inch, .53 * inch, f"Page {doc.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(str(path), leftMargin=.75 * inch, rightMargin=.75 * inch,
                                 topMargin=.67 * inch, bottomMargin=.78 * inch, title="Interview Feedback",
                                 author="InterviewAI")
    document.build(story, onFirstPage=page_footer, onLaterPages=page_footer)


def pdf_file(owner_id: str, report: ReportDetail) -> Path:
    path = settings.reports / owner_id / (report.id + ".pdf")
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        staging = path.with_name(f"{report.id}.{uuid4().hex}.tmp")
        try:
            write_pdf(staging, report)
            try:
                staging.replace(path)
            except PermissionError:
                if not path.is_file():
                    raise
        finally:
            staging.unlink(missing_ok=True)
    return path
