import importlib.util
import io
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from jobs.models import Base, ExportJob, ReportOutbox
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("report_cleanup", ROOT / "tests/reporting/fixture.py")
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)


def seed(tmp_path, monkeypatch):
    url = "sqlite:///" + str(tmp_path / "jobs.db")
    monkeypatch.setenv("JOBS_DATABASE_URL", url)
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    subject, other = str(uuid4()), str(uuid4())
    ids = []
    with Session(engine) as s, s.begin():
        for owner in [subject, other]:
            job = ExportJob(
                request_id=str(uuid4()),
                request_hash="a" * 64,
                issuer="http://127.0.0.1:8180/realms/taskspace-portals",
                subject=owner,
                kind="WORK",
                permission_guard="a" * 64,
                state="SUCCEEDED",
                csv="Owned CSV",
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
            s.add(job)
            s.flush()
            ids.append(job.id)
            s.add(ReportOutbox(job_id=job.id, next_attempt_at=datetime.now(UTC)))
    return engine, subject, ids


def test_report_cleanup_removes_only_verified_subject_rows(tmp_path, monkeypatch, capsys):
    engine, subject, ids = seed(tmp_path, monkeypatch)
    try:
        monkeypatch.setattr(
            sys,
            "stdin",
            io.StringIO(
                json.dumps({"runId": str(uuid4()), "action": "cleanup", "subjects": [subject]})
            ),
        )
        cleanup.main()
        assert json.loads(capsys.readouterr().out)["cleaned"] is True
        with Session(engine) as s:
            assert s.get(ExportJob, ids[0]) is None and s.get(ReportOutbox, ids[0]) is None
            assert s.get(ExportJob, ids[1]).csv == "Owned CSV"
            assert s.get(ReportOutbox, ids[1]) is not None
    finally:
        engine.dispose()


@pytest.mark.parametrize("boundary", ["issuer", "worker", "publisher"])
def test_ambiguous_or_active_report_ownership_refuses_cleanup(tmp_path, monkeypatch, boundary):
    engine, subject, ids = seed(tmp_path, monkeypatch)
    try:
        with Session(engine) as s, s.begin():
            job = s.get(ExportJob, ids[0])
            if boundary == "issuer":
                job.issuer = "https://other.example"
            elif boundary == "worker":
                job.state, job.lease_until = "RUNNING", datetime.now(UTC) + timedelta(minutes=1)
            else:
                s.get(ReportOutbox, job.id).claim_until = datetime.now(UTC) + timedelta(minutes=1)
        monkeypatch.setattr(
            sys,
            "stdin",
            io.StringIO(
                json.dumps({"runId": str(uuid4()), "action": "cleanup", "subjects": [subject]})
            ),
        )
        with pytest.raises(ValueError):
            cleanup.main()
        with Session(engine) as s:
            assert len(s.scalars(select(ExportJob)).all()) == 2
            assert len(s.scalars(select(ReportOutbox)).all()) == 2
    finally:
        engine.dispose()
