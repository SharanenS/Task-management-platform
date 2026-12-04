"""Atomic outbox requests, requester-only access, leases and fenced report results."""

import csv
import hashlib
import io
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError

from .models import ExportJob, ReportOutbox


class ReportError(Exception):
    def __init__(self, code, status=409):
        self.code, self.status = code, status


def identifier(value):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ReportError("invalid_report", 400) from None


def aware(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def csv_result(snapshot):
    columns, rows = snapshot["columns"], snapshot["rows"]
    if not 1 <= len(columns) <= 16 or len(rows) > 5000:
        raise ReportError("report_too_large", 413)
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\r\n", quoting=csv.QUOTE_ALL)

    def safe(cell):
        if not isinstance(cell, str) or len(cell) > 2000 or "\x00" in cell:
            raise ReportError("invalid_report_data", 503)
        # Quoting alone does not neutralize spreadsheet formulas or leading controls.
        return (
            "'" + cell
            if cell.lstrip(" \t\r\n").startswith(("=", "+", "-", "@"))
            or cell.startswith(("\t", "\r", "\n"))
            else cell
        )

    writer.writerow([safe(c) for c in columns])
    for row in rows:
        if len(row["cells"]) != len(columns):
            raise ReportError("invalid_report_data", 503)
        writer.writerow([safe(c) for c in row["cells"]])
    result = stream.getvalue()
    if len(result.encode("utf-8")) > 2 * 1024 * 1024:
        raise ReportError("report_too_large", 413)
    return result


class ReportJobs:
    def __init__(self, sessions, source, now=None):
        self.sessions, self.source = sessions, source
        self.now = now or (lambda: datetime.now(UTC))

    @staticmethod
    def intent(kind, project_id):
        if kind not in {"WORK", "EMPLOYMENT"} or (kind == "EMPLOYMENT" and project_id is not None):
            raise ReportError("invalid_report", 400)
        return kind, identifier(project_id) if project_id is not None else None

    @staticmethod
    def view(job):
        return {
            "id": job.id,
            "kind": job.kind,
            "project_id": job.project_id,
            "state": job.state,
            "failure_code": job.failure_code,
            "created_at": aware(job.created_at).isoformat(),
            "completed_at": aware(job.completed_at).isoformat() if job.completed_at else None,
            "expires_at": aware(job.expires_at).isoformat(),
            "row_count": job.row_count,
            "title": job.title,
        }

    def preview(self, identity, kind, project_id):
        kind, project_id = self.intent(kind, project_id)
        return self.source(identity, kind, project_id)

    def request(self, identity, value):
        if (
            set(value) != {"request_id", "kind", "project_id", "confirm"}
            or value["confirm"] is not True
        ):
            raise ReportError("confirmation_required", 400)
        request_id = identifier(value["request_id"])
        kind, project_id = self.intent(value["kind"], value["project_id"])
        snapshot = self.preview(identity, kind, project_id)
        digest = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
        with self.sessions() as s, s.begin():
            previous = s.scalar(select(ExportJob).where(ExportJob.request_id == request_id))
            if previous:
                if (previous.issuer, previous.subject, previous.request_hash) != (
                    identity.issuer,
                    identity.subject,
                    digest,
                ):
                    raise ReportError("report_request_conflict")
                if previous.permission_guard != snapshot["guard"]:
                    raise ReportError("report_access_changed", 403)
                return self.view(previous)
            now = self.now()
            job = ExportJob(
                request_id=request_id,
                request_hash=digest,
                issuer=identity.issuer,
                subject=identity.subject,
                kind=kind,
                project_id=project_id,
                permission_guard=snapshot["guard"],
                expires_at=now + timedelta(hours=24),
                created_at=now,
            )
            s.add(job)
            try:
                s.flush()
            except IntegrityError:
                raise ReportError("report_request_conflict") from None
            s.add(ReportOutbox(job_id=job.id, next_attempt_at=now))
            return self.view(job)

    def owned(self, s, identity, job_id):
        job = s.get(ExportJob, identifier(job_id))
        if not job or (job.issuer, job.subject) != (identity.issuer, identity.subject):
            raise ReportError("report_not_found", 404)
        return job

    def check(self, identity, job):
        snapshot = self.source(identity, job.kind, job.project_id)
        if snapshot["guard"] != job.permission_guard:
            raise ReportError("report_access_changed", 403)
        return snapshot

    def list(self, identity, page=0):
        if type(page) is not int or not 0 <= page <= 10000:
            raise ReportError("invalid_report", 400)
        # Current account authority is checked even for an empty list.
        self.source.actor(identity)
        with self.sessions() as s:
            rows = s.scalars(
                select(ExportJob)
                .where(ExportJob.issuer == identity.issuer, ExportJob.subject == identity.subject)
                .order_by(ExportJob.created_at.desc(), ExportJob.id)
                .offset(page * 25)
                .limit(26)
            ).all()
            return {
                "items": [
                    {**self.view(r), "row_count": None, "title": None, "project_id": None}
                    for r in rows[:25]
                ],
                "has_more": len(rows) > 25,
            }

    def status(self, identity, job_id):
        with self.sessions() as s:
            job = self.owned(s, identity, job_id)
            self.check(identity, job)
            return self.view(job)

    def download(self, identity, job_id):
        with self.sessions() as s:
            job = self.owned(s, identity, job_id)
            self.check(identity, job)
            if aware(job.expires_at) <= self.now():
                raise ReportError("report_expired", 410)
            if job.state != "SUCCEEDED" or job.csv is None:
                raise ReportError("report_not_ready")
            return {"csv": job.csv, "filename": "dailygo-report-" + job.id + ".csv"}

    def claim(self, job_id):
        token, now = str(uuid4()), self.now()
        with self.sessions() as s, s.begin():
            # Atomic compare-and-set works across workers; no SQLite-only locking assumption.
            result = s.execute(
                update(ExportJob)
                .execution_options(synchronize_session=False)
                .where(
                    ExportJob.id == identifier(job_id),
                    ExportJob.attempts < 5,
                    ExportJob.expires_at > now,
                    or_(
                        ExportJob.state == "PENDING",
                        (ExportJob.state == "RUNNING") & (ExportJob.lease_until <= now),
                    ),
                )
                .values(
                    state="RUNNING",
                    lease_token=token,
                    lease_until=now + timedelta(seconds=60),
                    attempts=ExportJob.attempts + 1,
                    failure_code=None,
                )
            )
            return token if result.rowcount == 1 else None

    def execute(self, job_id):
        token = self.claim(job_id)
        if token is None:
            return False
        with self.sessions() as s:
            job = s.get(ExportJob, job_id)
            from taskspace_security.tokens import Identity

            identity = Identity(job.issuer, job.subject)
            kind, project_id, guard = job.kind, job.project_id, job.permission_guard
        try:
            snapshot = self.source(identity, kind, project_id)
            if snapshot["guard"] != guard:
                raise ReportError("report_access_changed", 403)
            csv = csv_result(snapshot)
            # Recheck after calculation as well as before it; never publish after known revocation.
            if self.source(identity, kind, project_id)["guard"] != guard:
                raise ReportError("report_access_changed", 403)
            state, failure = "SUCCEEDED", None
        except ReportError as error:
            state = (
                "PENDING"
                if error.status >= 500
                else "DENIED"
                if error.status in {401, 403, 404}
                else "FAILED"
            )
            failure = error.code
            csv, snapshot = None, {}
        except Exception:
            state, failure, csv, snapshot = "PENDING", "report_source_unavailable", None, {}
        now = self.now()
        with self.sessions() as s, s.begin():
            current = s.get(ExportJob, job_id)
            if state == "PENDING" and current.attempts >= 5:
                state = "FAILED"
            changed = s.execute(
                update(ExportJob)
                .execution_options(synchronize_session=False)
                .where(
                    ExportJob.id == job_id,
                    ExportJob.state == "RUNNING",
                    ExportJob.lease_token == token,
                    ExportJob.lease_until > now,
                    ExportJob.expires_at > now,
                )
                .values(
                    state=state,
                    failure_code=failure,
                    csv=csv,
                    lease_token=None,
                    lease_until=None,
                    title=snapshot.get("title"),
                    row_count=len(snapshot["rows"]) if csv is not None else None,
                    completed_at=now if state != "PENDING" else None,
                )
            )
            if changed.rowcount and state == "PENDING":
                outbox = s.get(ReportOutbox, job_id)
                outbox.published_at, outbox.claim_token, outbox.claim_until = None, None, None
                outbox.next_attempt_at = now + timedelta(seconds=10)
            return changed.rowcount == 1
