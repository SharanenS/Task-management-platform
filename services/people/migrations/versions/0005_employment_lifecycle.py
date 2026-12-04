"""Add retained employment/handover records without altering existing data."""

import sqlalchemy as sa
from alembic import op

revision = "0005_employment_lifecycle"
down_revision = "0004_company_structure"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "employment_cases",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column(
            "employee_id",
            sa.String(36),
            sa.ForeignKey("employee_profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("access_state", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("employee_version", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column(
            "department_id",
            sa.String(36),
            sa.ForeignKey("departments.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "job_title_id",
            sa.String(36),
            sa.ForeignKey("job_titles.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "manager_id",
            sa.String(36),
            sa.ForeignKey("employee_profiles.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "access_state IN ('NONE','PENDING','RESOLVED','DECLINED')", name="ck_employment_access"
        ),
        sa.CheckConstraint(
            "kind IN ('ONBOARDING','TRANSFER','OFFBOARDING')", name="ck_employment_kind"
        ),
        sa.CheckConstraint("state IN ('OPEN','COMPLETE','CANCELLED')", name="ck_employment_state"),
        sa.CheckConstraint("version >= 1", name="ck_employment_version"),
    )
    op.create_index(
        "ix_employment_cases_employee_id", "employment_cases", ["employee_id"], unique=False
    )
    op.create_index(
        "uq_open_employment_case",
        "employment_cases",
        ["employee_id"],
        unique=True,
        postgresql_where=sa.text("state = 'OPEN'"),
        sqlite_where=sa.text("state = 'OPEN'"),
    )
    op.create_table(
        "employment_events",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column(
            "case_id",
            sa.String(36),
            sa.ForeignKey("employment_cases.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column(
            "actor_id",
            sa.String(36),
            sa.ForeignKey("accounts.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("actor_name", sa.String(150), nullable=False),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("note", sa.String(1000), nullable=False),
        sa.Column("before", sa.Text(), nullable=False),
        sa.Column("after", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("request_id", name=None),
    )
    op.create_index("ix_employment_events_case_id", "employment_events", ["case_id"], unique=False)


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM employment_cases")):
        raise RuntimeError("Retained lifecycle history must be preserved before downgrade")
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM employment_events")):
        raise RuntimeError("Retained lifecycle history must be preserved before downgrade")
    op.drop_table("employment_events")
    op.drop_table("employment_cases")
