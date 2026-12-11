"""Add private resumes and interview resume references."""
import sqlalchemy as sa

from alembic import op

revision = "0003_resumes"
down_revision = "0002_interviews"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "resumes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(220), nullable=False),
        sa.Column("source", sa.String(12), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_resumes_user_created", "resumes", ["user_id", "created_at"])
    op.add_column("interviews", sa.Column("resume_id", sa.String(36)))
    op.create_foreign_key("fk_interviews_resume_id", "interviews", "resumes", ["resume_id"], ["id"], ondelete="SET NULL")


def downgrade():
    op.drop_constraint("fk_interviews_resume_id", "interviews", type_="foreignkey")
    op.drop_column("interviews", "resume_id")
    op.drop_table("resumes")
