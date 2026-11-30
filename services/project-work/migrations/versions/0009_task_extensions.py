"""Retain extension requests, proposed impact and atomic decision provenance."""

import sqlalchemy as sa
from alembic import op

revision = "0009_task_extensions"
down_revision = "0008_completion_reviews"
branch_labels = depends_on = None


def col(name, length=None, nullable=False):
    return sa.Column(name, sa.String(length) if length else sa.Text(), nullable=nullable)


def fk(name, target, unique=False, nullable=False):
    return sa.Column(
        name,
        sa.String(36),
        sa.ForeignKey(target, ondelete="RESTRICT"),
        unique=unique,
        nullable=nullable,
    )


def upgrade():
    op.create_table(
        "task_extension_requests",
        sa.Column("id", sa.String(36), primary_key=True),
        fk("task_id", "work_tasks.id"),
        fk("assignment_id", "task_assignments.id"),
        sa.Column("request_id", sa.String(36), unique=True, nullable=False),
        col("request_hash", 64),
        col("assignee_id", 36),
        col("assignee_name", 150),
        sa.Column("days", sa.Integer(), nullable=False),
        col("reason"),
        col("status", 24),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("days >= 1 AND days <= 3660", name="ck_extension_days"),
        sa.CheckConstraint(
            "status IN ('PENDING','APPROVED','REPLAN_REQUESTED')",
            name="ck_extension_status",
        ),
    )
    op.create_index("ix_task_extension_requests_task_id", "task_extension_requests", ["task_id"])
    op.create_index(
        "uq_pending_task_extension",
        "task_extension_requests",
        ["task_id"],
        unique=True,
        postgresql_where=sa.text("closed_at IS NULL"),
        sqlite_where=sa.text("closed_at IS NULL"),
    )
    op.create_table(
        "task_extension_assessments",
        sa.Column("id", sa.String(36), primary_key=True),
        fk("extension_id", "task_extension_requests.id"),
        fk("delivery_assessment_id", "project_delivery_assessments.id", unique=True),
        col("actor_id", 36),
        col("actor_name", 150),
        sa.Column("project_version", sa.Integer(), nullable=False),
        sa.Column("task_version", sa.Integer(), nullable=False),
        sa.Column("extension_version", sa.Integer(), nullable=False),
        col("source_hash", 64),
        col("before"),
        col("after"),
        col("reason"),
        col("affected_team", 300),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_task_extension_assessments_extension_id",
        "task_extension_assessments",
        ["extension_id"],
    )
    op.create_table(
        "task_extension_decisions",
        sa.Column("id", sa.String(36), primary_key=True),
        fk("extension_id", "task_extension_requests.id", unique=True),
        fk("assessment_id", "task_extension_assessments.id"),
        sa.Column("request_id", sa.String(36), unique=True, nullable=False),
        col("request_hash", 64),
        col("actor_id", 36),
        col("actor_name", 150),
        col("outcome", 24),
        col("reason"),
        sa.Column("self_approval", sa.Boolean(), nullable=False),
        fk("fallback_id", "project_review_fallbacks.id", nullable=True),
        fk("owner_decision_id", "project_owner_decisions.id", nullable=True),
        fk("schedule_change_id", "task_schedule_changes.id", nullable=True),
        sa.Column("project_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "outcome IN ('APPROVE','REVISE_DEADLINE','ACCEPT_FORECAST_LATE','REQUEST_REPLAN')",
            name="ck_extension_outcome",
        ),
        sa.CheckConstraint("NOT self_approval OR outcome = 'APPROVE'", name="ck_extension_self"),
    )


def downgrade():
    tables = (
        "task_extension_decisions",
        "task_extension_assessments",
        "task_extension_requests",
    )
    if any(op.get_bind().scalar(sa.text("SELECT count(*) FROM " + t)) for t in tables):
        raise RuntimeError("Retained extension evidence prevents downgrade")
    for table in tables:
        op.drop_table(table)
