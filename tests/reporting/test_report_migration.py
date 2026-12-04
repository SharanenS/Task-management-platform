from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from jobs.models import Base, ExportJob
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from test_report_jobs import jobs as jobs
from test_report_jobs import requested

ROOT = Path(__file__).resolve().parents[2]


def test_jobs_migration_matches_models_and_refuses_destroying_retained_jobs(tmp_path, monkeypatch):
    url = "sqlite:///" + str(tmp_path / "reports.db")
    monkeypatch.setenv("JOBS_DATABASE_URL", url)
    config = Config()
    config.set_main_option("script_location", str(ROOT / "services/jobs/migrations"))
    command.upgrade(config, "head")
    engine = create_engine(url)
    try:
        with engine.connect() as c:
            assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        from datetime import UTC, datetime, timedelta

        with Session(engine) as s, s.begin():
            s.add(
                ExportJob(
                    request_id=str(uuid4()),
                    request_hash="a" * 64,
                    issuer="https://identity.example",
                    subject=str(uuid4()),
                    kind="WORK",
                    permission_guard="a" * 64,
                    expires_at=datetime.now(UTC) + timedelta(hours=1),
                )
            )
        with pytest.raises(RuntimeError, match="Retained report jobs"):
            command.downgrade(config, "base")
    finally:
        engine.dispose()


def test_fifth_interrupted_attempt_becomes_terminal_instead_of_stuck_running(jobs):
    from datetime import timedelta

    from jobs.models import ExportJob
    from jobs.publication import recover

    service, sessions, _, clock, _ = jobs
    job, _ = requested(jobs)
    for _ in range(5):
        assert service.claim(job["id"])
        clock[0] += timedelta(seconds=61)
        recover(sessions, clock[0])
    with sessions() as s:
        row = s.get(ExportJob, job["id"])
        assert row.state == "FAILED" and row.failure_code == "attempt_limit" and row.csv is None
