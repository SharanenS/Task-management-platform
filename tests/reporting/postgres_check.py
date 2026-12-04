"""Synthetic requester concurrency and schema parity in the jobs-owned database."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from jobs.domain import ReportError, ReportJobs
from jobs.models import Base, ExportJob, ReportOutbox
from jobs.publication import recover
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import sessionmaker
from taskspace_security.tokens import Identity


def main():
    engine = create_engine(os.environ["JOBS_DATABASE_URL"], hide_parameters=True)
    sessions = sessionmaker(engine)
    run_id = str(uuid4())
    identity = Identity("https://report-acceptance.invalid/" + run_id, run_id)
    # Future synthetic time keeps this probe's outbox away from the live publisher.
    # Execution/recovery use the injected clock and touch only the exact probe job.
    now = [datetime.now(UTC) + timedelta(hours=2)]
    barrier = Barrier(2)
    racing = [True]

    def source(actor, kind, project_id):
        assert actor == identity and kind == "WORK" and project_id is None
        if racing[0]:
            barrier.wait(timeout=10)
        return {
            "guard": "a" * 64,
            "title": "Owned concurrency report",
            "columns": ["Reference"],
            "rows": [{"key": run_id, "cells": [run_id]}],
        }

    service = ReportJobs(sessions, source, lambda: now[0])
    value = dict(request_id=str(uuid4()), kind="WORK", project_id=None, confirm=True)

    def retained():
        with engine.connect() as c:
            rows = [
                dict(r)
                for r in c.execute(
                    select(ExportJob).where(ExportJob.issuer != identity.issuer)
                ).mappings()
            ]
            boxes = [
                dict(r)
                for r in c.execute(
                    select(ReportOutbox).join(ExportJob).where(ExportJob.issuer != identity.issuer)
                ).mappings()
            ]
        return hashlib.sha256(
            json.dumps(
                [sorted(rows, key=str), sorted(boxes, key=str)], default=str, sort_keys=True
            ).encode()
        ).hexdigest()

    before = retained()
    passed = False
    try:
        with engine.connect() as c:
            assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []

        def request():
            try:
                return service.request(identity, value)["id"]
            except ReportError as error:
                assert error.code == "report_request_conflict"
                return None

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: request(), range(2)))
        ids = {r for r in results if r}
        assert len(ids) == 1
        job_id = ids.pop()
        racing[0] = False
        assert service.request(identity, value)["id"] == job_id
        with sessions() as s:
            assert (
                len(s.scalars(select(ExportJob).where(ExportJob.issuer == identity.issuer)).all())
                == 1
            )
            assert s.get(ReportOutbox, job_id)
        with ThreadPoolExecutor(2) as pool:
            claims = list(pool.map(lambda _: service.claim(job_id), range(2)))
        assert sum(token is not None for token in claims) == 1
        now[0] += timedelta(seconds=61)
        recover(sessions, now[0], [job_id])
        assert service.execute(job_id) and not service.execute(job_id)
        assert run_id in service.download(identity, job_id)["csv"]
        passed = True
    finally:
        racing[0] = False
        with sessions() as s, s.begin():
            jobs = s.scalars(select(ExportJob).where(ExportJob.issuer == identity.issuer)).all()
            assert all(j.subject == run_id and j.request_id == value["request_id"] for j in jobs)
            owned = [j.id for j in jobs]
            s.execute(delete(ReportOutbox).where(ReportOutbox.job_id.in_(owned)))
            s.execute(
                delete(ExportJob).where(
                    ExportJob.id.in_(owned), ExportJob.issuer == identity.issuer
                )
            )
        assert retained() == before
        engine.dispose()
    assert passed
    print(
        json.dumps(
            {
                "schemaParityVerified": True,
                "requestConcurrencyVerified": True,
                "singleLeaseVerified": True,
                "redeliveryAndRecoveryVerified": True,
                "existingRowsPreserved": True,
                "scopedCleanupVerified": True,
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Report PostgreSQL probe failed; private diagnostics omitted")
        raise SystemExit(1)
