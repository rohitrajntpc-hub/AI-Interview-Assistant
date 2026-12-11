"""Persist structured scores and consolidated feedback reports."""
import sqlalchemy as sa

from alembic import op

revision = "0005_feedback"
down_revision = "0004_live"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "evaluations",
        sa.Column("answer_id", sa.String(36), sa.ForeignKey("interview_answers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("rubric", sa.String(15), nullable=False),
        sa.Column("source", sa.String(12), nullable=False),
        sa.Column("overall", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("assessment", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "feedback_reports",
        sa.Column("interview_id", sa.String(36), sa.ForeignKey("interviews.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("source", sa.String(12), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table("feedback_reports")
    op.drop_table("evaluations")
