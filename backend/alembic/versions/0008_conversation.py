"""Persist conversation transcripts and the paused interview clock."""
import sqlalchemy as sa

from alembic import op

revision = "0008_conversation"
down_revision = "0007_resume_index"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("interview_sessions", sa.Column("conversation", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("interview_sessions", sa.Column("paused_at", sa.DateTime(timezone=True)))
    op.add_column("interview_sessions", sa.Column("paused_seconds", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    op.drop_column("interview_sessions", "paused_seconds")
    op.drop_column("interview_sessions", "paused_at")
    op.drop_column("interview_sessions", "conversation")
