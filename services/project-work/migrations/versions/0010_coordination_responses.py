"""Persist private recipient responses without rewriting request history."""

import sqlalchemy as sa
from alembic import op

revision = "0010_coordination_responses"
down_revision = "0009_task_extensions"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "coordination_responses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "recipient_id",
            sa.String(36),
            sa.ForeignKey("coordination_recipients.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("action", sa.String(16), nullable=False),
        sa.UniqueConstraint("recipient_id", "action", name="uq_coordination_response_action"),
        sa.CheckConstraint(
            "action IN ('ACKNOWLEDGE','RESPOND')",
            name="ck_coordination_response_action",
        ),
        sa.Column("request_id", sa.String(36), nullable=False, unique=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM coordination_responses LIMIT 1")).first():
        raise RuntimeError("Retained coordination responses prevent downgrade")
    op.drop_table("coordination_responses")
