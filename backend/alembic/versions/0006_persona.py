"""Persist interviewer and speech preferences."""
import sqlalchemy as sa

from alembic import op

revision = "0006_persona"
down_revision = "0005_feedback"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("interviews", sa.Column(
        "interviewer_persona_id", sa.String(20), nullable=False, server_default="maya",
    ))
    op.add_column("user_profiles", sa.Column(
        "default_interviewer_persona", sa.String(20), nullable=False, server_default="random",
    ))
    op.add_column("user_profiles", sa.Column("voice_rate", sa.Float(), nullable=False, server_default="1"))
    op.add_column("user_profiles", sa.Column("voice_pitch", sa.Float(), nullable=False, server_default="1"))
    op.add_column("user_profiles", sa.Column("voice_muted", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    for name in ("voice_muted", "voice_pitch", "voice_rate", "default_interviewer_persona"):
        op.drop_column("user_profiles", name)
    op.drop_column("interviews", "interviewer_persona_id")
