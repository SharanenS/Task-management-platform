import csv
import io
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from jobs.domain import ReportError, ReportJobs, csv_result
from jobs.models import Base, ExportJob, ReportOutbox
from jobs.publication import publish_one, recover
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from taskspace_security.tokens import Identity


class Source:
    guard = "a" * 64
    enabled = True
    unavailable = False

    def actor(self, identity):
        if not self.enabled:
            raise ReportError("report_access_denied", 403)
        return {"account_id": identity.subject, "company_roles": ["EMPLOYEE"]}

    def __call__(self, identity, kind, project_id):
        self.actor(identity)
        if self.unavailable:
            raise ConnectionError("private response must not be exposed")
        return {
            "guard": self.guard,
            "title": "Personal work report",
            "columns": ["Task", "Status"],
            "rows": [{"key": "one", "cells": ["Owned task", "PENDING"]}],
        }


@pytest.fixture
def jobs():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    source = Source()
    clock = [datetime(2026, 12, 4, 10, tzinfo=UTC)]
    service = ReportJobs(sessions, source, lambda: clock[0])
    actor = Identity("https://identity.example/realms/taskspace-portals", str(uuid4()))
    yield service, sessions, source, clock, actor
    engine.dispose()


def requested(jobs):
    service, _, _, _, actor = jobs
    value = {"request_id": str(uuid4()), "kind": "WORK", "project_id": None, "confirm": True}
    return service.request(actor, value), value


def test_atomic_request_and_exact_replay_create_one_job_and_outbox(jobs):
    service, sessions, _, _, actor = jobs
    job, value = requested(jobs)
    assert job["state"] == "PENDING"
    assert service.request(actor, value) == job
    with sessions() as s:
        assert s.scalar(select(func.count()).select_from(ExportJob)) == 1
        assert s.scalar(select(func.count()).select_from(ReportOutbox)) == 1
    with pytest.raises(ReportError, match="report_request_conflict"):
        service.request(Identity(actor.issuer, str(uuid4())), value)


def test_redelivery_produces_one_result_and_requester_only_download(jobs):
    service, sessions, _, _, actor = jobs
    job, _ = requested(jobs)
    assert service.execute(job["id"]) is True
    assert service.execute(job["id"]) is False
    assert "Owned task" in service.download(actor, job["id"])["csv"]
    with sessions() as s:
        assert s.get(ExportJob, job["id"]).attempts == 1
    for other in [
        Identity(actor.issuer, str(uuid4())),
        Identity("https://other.example", actor.subject),
    ]:
        with pytest.raises(ReportError, match="report_not_found"):
            service.download(other, job["id"])


def test_revocation_before_generation_never_writes_private_csv(jobs):
    service, sessions, source, _, _ = jobs
    job, _ = requested(jobs)
    source.enabled = False
    assert service.execute(job["id"])
    with sessions() as s:
        row = s.get(ExportJob, job["id"])
        assert row.state == "DENIED" and row.csv is None


def test_reassignment_or_role_change_blocks_snapshot_replay_status_and_download(jobs):
    service, _, source, _, actor = jobs
    job, value = requested(jobs)
    service.execute(job["id"])
    source.guard = "b" * 64
    for operation in [
        lambda: service.request(actor, value),
        lambda: service.status(actor, job["id"]),
        lambda: service.download(actor, job["id"]),
    ]:
        with pytest.raises(ReportError, match="report_access_changed"):
            operation()


def test_source_outage_retains_outbox_and_recovers_same_job(jobs):
    service, sessions, source, clock, actor = jobs
    job, _ = requested(jobs)
    source.unavailable = True
    assert service.execute(job["id"])
    with sessions() as s:
        row = s.get(ExportJob, job["id"])
        assert (
            row.state == "PENDING"
            and row.failure_code == "report_source_unavailable"
            and row.csv is None
        )
        assert s.get(ReportOutbox, job["id"]).published_at is None
    clock[0] += timedelta(seconds=11)
    source.unavailable = False
    assert service.execute(job["id"])
    assert service.status(actor, job["id"])["state"] == "SUCCEEDED"


def test_outage_attempts_are_bounded(jobs):
    service, sessions, source, clock, _ = jobs
    job, _ = requested(jobs)
    source.unavailable = True
    for _ in range(5):
        assert service.execute(job["id"])
        clock[0] += timedelta(seconds=11)
    assert service.execute(job["id"]) is False
    with sessions() as s:
        assert s.get(ExportJob, job["id"]).state == "FAILED"


def test_worker_death_is_recovered_and_old_worker_is_fenced(jobs):
    service, sessions, source, clock, actor = jobs
    job, _ = requested(jobs)
    original = source.__class__.__call__
    fired = []

    def delayed(self, identity, kind, project_id):
        if not fired:
            fired.append(True)
            clock[0] += timedelta(seconds=61)
            recover(sessions, clock[0])
            assert service.claim(job["id"])
        return original(self, identity, kind, project_id)

    from unittest.mock import patch

    with patch.object(Source, "__call__", delayed):
        assert service.execute(job["id"]) is False
    with sessions() as s:
        row = s.get(ExportJob, job["id"])
        assert row.state == "RUNNING" and row.attempts == 2 and row.csv is None
    clock[0] += timedelta(seconds=61)
    recover(sessions, clock[0])
    assert service.execute(job["id"])
    assert service.download(actor, job["id"])["csv"]


def test_outbox_publish_failure_and_confirmation_use_opaque_id_only(jobs):
    _, sessions, _, clock, _ = jobs
    job, _ = requested(jobs)
    seen = []

    def fail(job_id):
        seen.append(job_id)
        raise ConnectionError("broker unavailable")

    assert publish_one(sessions, fail, clock[0])
    with sessions() as s:
        assert s.get(ReportOutbox, job["id"]).published_at is None
    clock[0] += timedelta(seconds=11)
    assert publish_one(sessions, seen.append, clock[0])
    assert seen == [job["id"], job["id"]]
    with sessions() as s:
        assert s.get(ReportOutbox, job["id"]).published_at is not None


def test_fast_worker_retry_cannot_be_overwritten_by_late_publication_ack(jobs):
    service, sessions, source, clock, _ = jobs
    job, _ = requested(jobs)
    source.unavailable = True
    assert publish_one(sessions, service.execute, clock[0])
    with sessions() as s:
        assert s.get(ReportOutbox, job["id"]).published_at is None


def test_expiry_denies_download_and_purges_stored_csv(jobs):
    service, sessions, _, clock, actor = jobs
    job, _ = requested(jobs)
    service.execute(job["id"])
    clock[0] += timedelta(hours=25)
    with pytest.raises(ReportError, match="report_expired"):
        service.download(actor, job["id"])
    recover(sessions, clock[0])
    with sessions() as s:
        assert s.get(ExportJob, job["id"]).csv is None


@pytest.mark.parametrize(
    "value", ["=SUM(1,1)", "+cmd", "-cmd", "@cmd", "  =1+1", "\ttext", "\rtext"]
)
def test_csv_neutralizes_spreadsheet_formulas_even_when_quoted(value):
    result = csv_result({"columns": ["Task"], "rows": [{"cells": [value]}]})
    assert list(csv.reader(io.StringIO(result)))[1][0] == "'" + value


def test_csv_preserves_delimiters_unicode_and_empty_values():
    result = csv_result({"columns": ["Task", "Date"], "rows": [{"cells": ['A, "B" / café', ""]}]})
    assert list(csv.reader(io.StringIO(result)))[1] == ['A, "B" / café', ""]
