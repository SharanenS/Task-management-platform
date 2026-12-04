"""Create the independently owned durable report export store."""

import sqlalchemy as sa
from alembic import op

revision = "0001_report_exports"
down_revision = None
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "export_jobs",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("subject", sa.String(36), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("project_id", sa.String(36), nullable=True),
        sa.Column("permission_guard", sa.String(64), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("lease_token", sa.String(36), nullable=True),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(40), nullable=True),
        sa.Column("csv", sa.Text(), nullable=True),
        sa.Column("title", sa.String(100), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("request_id", name=None),
        sa.CheckConstraint("attempts >= 0 AND attempts <= 5", name="ck_export_attempts"),
        sa.CheckConstraint("kind IN ('WORK','EMPLOYMENT')", name="ck_export_kind"),
        sa.CheckConstraint(
            "state IN ('PENDING','RUNNING','SUCCEEDED','FAILED','DENIED')", name="ck_export_state"
        ),
    )
    op.create_index("ix_export_jobs_issuer", "export_jobs", ["issuer"], unique=False)
    op.create_index("ix_export_jobs_subject", "export_jobs", ["subject"], unique=False)
    op.create_table(
        "report_outbox",
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("export_jobs.id", ondelete="RESTRICT"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claim_token", sa.String(36), nullable=True),
        sa.Column("claim_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM export_jobs")):
        raise RuntimeError("Retained report jobs must be preserved before downgrade")
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM report_outbox")):
        raise RuntimeError("Retained report jobs must be preserved before downgrade")
    op.drop_table("report_outbox")
    op.drop_table("export_jobs")
