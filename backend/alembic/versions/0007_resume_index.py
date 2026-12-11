"""Index the nullable foreign key used when deleting a saved resume."""
from alembic import op

revision = "0007_resume_index"
down_revision = "0006_persona"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_interviews_resume_id", "interviews", ["resume_id"])


def downgrade():
    op.drop_index("ix_interviews_resume_id", table_name="interviews")
