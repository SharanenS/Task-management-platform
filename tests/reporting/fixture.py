"""Receipt-owned export cleanup; caller verifies exact disposable identities first."""

import json
import os
import sys
from datetime import UTC, datetime
from uuid import UUID

from jobs.domain import aware
from jobs.models import ExportJob, ReportOutbox
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session


def main():
    value = json.load(sys.stdin)
    run_id = str(UUID(value["runId"]))
    if value["action"] not in {"inspect", "cleanup"}:
        raise ValueError("Invalid report fixture action")
    subjects = [str(UUID(subject)) for subject in value["subjects"]]
    if not 1 <= len(subjects) <= 3 or len(set(subjects)) != len(subjects):
        raise ValueError("Invalid report fixture ownership")
    issuer = "http://127.0.0.1:8180/realms/taskspace-portals"
    engine = create_engine(os.environ["JOBS_DATABASE_URL"], hide_parameters=True)
    try:
        with Session(engine) as s, s.begin():
            jobs = s.scalars(
                select(ExportJob).where(ExportJob.subject.in_(subjects)).with_for_update()
            ).all()
            if any(j.issuer != issuer for j in jobs):
                raise ValueError("Report fixture issuer mismatch")
            ids = [j.id for j in jobs]
            boxes = s.scalars(select(ReportOutbox).where(ReportOutbox.job_id.in_(ids))).all()
            if value["action"] == "cleanup":
                now = datetime.now(UTC)
                if any(
                    j.state == "RUNNING" and j.lease_until and aware(j.lease_until) > now
                    for j in jobs
                ):
                    raise ValueError("Owned report worker still holds an execution lease")
                if any(b.claim_until and aware(b.claim_until) > now for b in boxes):
                    raise ValueError("Owned report publication still in progress")
                s.execute(delete(ReportOutbox).where(ReportOutbox.job_id.in_(ids)))
                s.execute(
                    delete(ExportJob).where(
                        ExportJob.id.in_(ids),
                        ExportJob.issuer == issuer,
                        ExportJob.subject.in_(subjects),
                    )
                )
                s.flush()
                assert not s.scalar(
                    select(ExportJob.id).where(ExportJob.subject.in_(subjects)).limit(1)
                )
                print(json.dumps({"runId": run_id, "cleaned": True, "jobs": 0, "outbox": 0}))
            else:
                print(json.dumps({"runId": run_id, "jobs": len(jobs), "outbox": len(boxes)}))
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Scoped report fixture rejected; private diagnostics omitted", file=sys.stderr)
        sys.exit(1)
