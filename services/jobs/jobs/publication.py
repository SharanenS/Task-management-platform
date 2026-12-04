"""Recoverable outbox delivery; only broker-confirmed publication is recorded."""

from datetime import timedelta
from uuid import uuid4

from sqlalchemy import or_, select, true, update

from .models import ExportJob, ReportOutbox


def recover(sessions, now, job_ids=None):
    allowed = ExportJob.id.in_(job_ids) if job_ids is not None else true()
    with sessions() as s, s.begin():
        s.execute(
            update(ExportJob)
            .execution_options(synchronize_session=False)
            .where(allowed, ExportJob.expires_at <= now)
            .values(
                state="FAILED",
                failure_code="report_expired",
                csv=None,
                lease_token=None,
                lease_until=None,
            )
        )
        stale = s.scalars(
            select(ExportJob)
            .where(allowed, ExportJob.state == "RUNNING", ExportJob.lease_until <= now)
            .with_for_update(skip_locked=True)
        ).all()
        for job in stale:
            job.state = "PENDING" if job.attempts < 5 else "FAILED"
            job.failure_code = "execution_interrupted" if job.attempts < 5 else "attempt_limit"
            job.lease_until = job.lease_token = None
            if job.state == "PENDING":
                box = s.get(ReportOutbox, job.id)
                box.published_at = box.claim_token = box.claim_until = None
                box.next_attempt_at = now
        # A published message with no execution can be safely redelivered after a grace period.
        boxes = s.scalars(
            select(ReportOutbox)
            .join(ExportJob)
            .where(
                allowed,
                ExportJob.state == "PENDING",
                ReportOutbox.published_at <= now - timedelta(seconds=45),
            )
        ).all()
        for box in boxes:
            box.published_at = box.claim_token = box.claim_until = None


def publish_one(sessions, send, now):
    token = str(uuid4())
    with sessions() as s, s.begin():
        job_id = s.scalar(
            select(ReportOutbox.job_id)
            .join(ExportJob)
            .where(
                ExportJob.state == "PENDING",
                ExportJob.expires_at > now,
                ReportOutbox.published_at.is_(None),
                ReportOutbox.next_attempt_at <= now,
                or_(ReportOutbox.claim_until.is_(None), ReportOutbox.claim_until <= now),
            )
            .order_by(ReportOutbox.next_attempt_at, ReportOutbox.job_id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job_id is None:
            return False
        changed = s.execute(
            update(ReportOutbox)
            .execution_options(synchronize_session=False)
            .where(
                ReportOutbox.job_id == job_id,
                ReportOutbox.published_at.is_(None),
                or_(ReportOutbox.claim_until.is_(None), ReportOutbox.claim_until <= now),
            )
            .values(claim_token=token, claim_until=now + timedelta(seconds=30))
        )
        if changed.rowcount != 1:
            return False
    try:
        send(job_id)  # configured publisher confirms; message contains only the opaque job UUID
        values = {"published_at": now, "claim_until": None, "claim_token": None}
    except Exception:
        values = {
            "claim_until": None,
            "claim_token": None,
            "next_attempt_at": now + timedelta(seconds=10),
        }
    with sessions() as s, s.begin():
        s.execute(
            update(ReportOutbox)
            .execution_options(synchronize_session=False)
            .where(ReportOutbox.job_id == job_id, ReportOutbox.claim_token == token)
            .values(**values)
        )
    return True
