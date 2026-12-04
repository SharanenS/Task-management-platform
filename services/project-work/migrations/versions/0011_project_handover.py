"""Add retained employment/handover records without altering existing data."""

import sqlalchemy as sa
from alembic import op

revision = "0011_project_handover"
down_revision = "0010_coordination_responses"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "project_ownership_changes",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column(
            "project_id",
            sa.String(36),
            sa.ForeignKey("projects.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("actor_id", sa.String(36), nullable=False),
        sa.Column("previous_owner_id", sa.String(36), nullable=False),
        sa.Column("previous_owner_name", sa.String(150), nullable=False),
        sa.Column("owner_id", sa.String(36), nullable=False),
        sa.Column("owner_name", sa.String(150), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("project_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("request_id", name=None),
    )
    op.create_index(
        "ix_project_ownership_changes_project_id",
        "project_ownership_changes",
        ["project_id"],
        unique=False,
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM project_ownership_changes")):
        raise RuntimeError("Retained lifecycle history must be preserved before downgrade")
    op.drop_table("project_ownership_changes")
