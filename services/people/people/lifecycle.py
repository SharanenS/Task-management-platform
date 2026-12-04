"""Employment coordination never grants application roles or invokes the identity provider."""

import hashlib
import json
from uuid import uuid4

from sqlalchemy import func, select

from .access import AccessDenied, resolve_actor
from .hr import page_number
from .management import ManagementError, identifier, management_session
from .models import (
    AccountAudit,
    AccountProvisioning,
    Department,
    EmployeeProfile,
    EmploymentCase,
    EmploymentEvent,
    JobTitle,
)
from .organization import OrganizationManagement

ROLES = frozenset({"HR", "ADMIN"})
KINDS = {"ONBOARDING", "TRANSFER", "OFFBOARDING"}
ACTIONS = {
    "OPEN",
    "NOTE",
    "REQUEST_ACCESS",
    "RESOLVE_ACCESS",
    "DECLINE_ACCESS",
    "COMPLETE",
    "CANCEL",
}


def words(value):
    if (
        not isinstance(value, str)
        or not 1 <= len(value.strip()) <= 1000
        or any(ord(c) < 32 and c not in "\n\t" for c in value)
    ):
        raise ManagementError("invalid_lifecycle_note", 400)
    return value.strip()


def state(row):
    return {"state": row.state, "access_state": row.access_state, "version": row.version}


class EmploymentLifecycle:
    def __init__(self, sessions, responsibilities=None):
        self.sessions = sessions
        self.responsibilities = responsibilities
        self.organization = OrganizationManagement(sessions, None, allowed_roles=ROLES)

    def employee(self, session, issuer, employee_id):
        return self.organization._employee(session, issuer, employee_id)

    def reference(self, identity, employee_id):
        with self.sessions() as s:
            actor = resolve_actor(s, identity)
            if actor.company_roles not in {("HR",), ("ADMIN",)}:
                raise AccessDenied()
            person = self.employee(s, identity.issuer, employee_id)
            reporting = s.scalar(
                select(func.count())
                .select_from(EmployeeProfile)
                .where(
                    EmployeeProfile.issuer == identity.issuer,
                    EmployeeProfile.active.is_(True),
                    EmployeeProfile.manager_id == person.id,
                )
            )
            return {"account_id": person.account_id, "reporting_employees": reporting}

    def workspace(self, identity, page=0):
        page = page_number(page)
        with management_session(self.sessions, identity, allowed_roles=ROLES) as (s, _):
            rows = s.scalars(
                select(EmploymentCase)
                .where(EmploymentCase.issuer == identity.issuer)
                .order_by(EmploymentCase.created_at.desc(), EmploymentCase.id)
                .offset(page * 25)
                .limit(26)
            ).all()
            return {"cases": [self.view(s, row) for row in rows[:25]], "has_more": len(rows) > 25}

    def view(self, s, row):
        person = self.employee(s, row.issuer, row.employee_id)
        events = s.scalars(
            select(EmploymentEvent)
            .where(EmploymentEvent.case_id == row.id)
            .order_by(EmploymentEvent.created_at.desc(), EmploymentEvent.id)
            .limit(26)
        ).all()
        return {
            "id": row.id,
            "employee_id": person.id,
            "employee_name": person.display_name,
            "employee_version": person.version,
            "kind": row.kind,
            **state(row),
            "reason": row.reason,
            "department_id": row.department_id,
            "job_title_id": row.job_title_id,
            "manager_id": row.manager_id,
            "history": [
                {
                    "id": e.id,
                    "action": e.action,
                    "actor_name": e.actor_name,
                    "note": e.note,
                    "created_at": e.created_at.isoformat(),
                }
                for e in events[:25]
            ],
            "has_more_history": len(events) > 25,
        }

    def change(self, identity, value):
        fields = {
            "request_id",
            "action",
            "case_id",
            "employee_id",
            "employee_version",
            "version",
            "kind",
            "reason",
            "department_id",
            "job_title_id",
            "manager_id",
            "confirm",
        }
        if not isinstance(value, dict) or set(value) - fields or value.get("action") not in ACTIONS:
            raise ManagementError("invalid_lifecycle_command", 400)
        if value.get("confirm") is not True:
            raise ManagementError("confirmation_required", 400)
        for key in ("version", "employee_version"):
            if value.get(key) is not None and (type(value[key]) is not int or value[key] < 1):
                raise ManagementError("invalid_lifecycle_command", 400)
        request_id = identifier(value.get("request_id"))
        note, action = words(value.get("reason")), value["action"]
        fingerprint = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
        with management_session(self.sessions, identity, allowed_roles=ROLES) as (s, actor):
            if action in {"RESOLVE_ACCESS", "DECLINE_ACCESS"} and actor.company_roles != ("ADMIN",):
                raise AccessDenied()
            old = s.scalar(select(EmploymentEvent).where(EmploymentEvent.request_id == request_id))
            if old:
                case = s.get(EmploymentCase, old.case_id)
                if (
                    case.issuer != identity.issuer
                    or old.actor_id != actor.account_id
                    or old.request_hash != fingerprint
                ):
                    raise ManagementError("lifecycle_replay_mismatch")
                return {
                    "entity_id": case.id,
                    **{k: json.loads(old.after)[k] for k in ("state", "access_state", "version")},
                }
            if action == "OPEN":
                person = self.employee(s, identity.issuer, value.get("employee_id"))
                kind = value.get("kind")
                if (
                    kind not in KINDS
                    or not person.active
                    or value.get("employee_version") != person.version
                ):
                    raise ManagementError("stale_employee")
                if s.scalar(
                    select(EmploymentCase.id)
                    .where(EmploymentCase.employee_id == person.id, EmploymentCase.state == "OPEN")
                    .limit(1)
                ):
                    raise ManagementError("employment_case_already_open")
                if kind != "TRANSFER" and any(
                    value.get(k) is not None
                    for k in ("department_id", "job_title_id", "manager_id")
                ):
                    raise ManagementError("invalid_lifecycle_command", 400)
                row = EmploymentCase(
                    id=str(uuid4()),
                    issuer=identity.issuer,
                    employee_id=person.id,
                    employee_version=person.version,
                    kind=kind,
                    reason=note,
                    state="OPEN",
                    access_state="NONE",
                    version=1,
                )
                if kind == "TRANSFER":
                    row.department_id = self.organization._unit(
                        s, identity.issuer, Department, value.get("department_id")
                    )
                    row.job_title_id = self.organization._unit(
                        s, identity.issuer, JobTitle, value.get("job_title_id")
                    )
                    row.manager_id = self.organization._manager(
                        s, identity.issuer, person.id, value.get("manager_id")
                    )
                s.add(row)
                s.flush()
                before = {}
            else:
                row = s.get(EmploymentCase, identifier(value.get("case_id")))
                if not row or row.issuer != identity.issuer:
                    raise ManagementError("employment_case_not_found", 404)
                if row.state != "OPEN" or value.get("version") != row.version:
                    raise ManagementError("stale_employment_case")
                person = self.employee(s, identity.issuer, row.employee_id)
                before = {**state(row), "employment": self.employment_state(person)}
                if action == "REQUEST_ACCESS":
                    if row.kind == "TRANSFER" or row.access_state == "PENDING":
                        raise ManagementError("invalid_access_request")
                    row.access_state = "PENDING"
                elif action in {"RESOLVE_ACCESS", "DECLINE_ACCESS"}:
                    if row.access_state != "PENDING":
                        raise ManagementError("invalid_access_request")
                    if action == "RESOLVE_ACCESS":
                        self.access_resolved(s, row, person)
                    row.access_state = "RESOLVED" if action == "RESOLVE_ACCESS" else "DECLINED"
                elif action == "COMPLETE":
                    self.complete(s, identity, row, person, value)
                    row.state = "COMPLETE"
                elif action == "CANCEL":
                    if row.access_state == "PENDING":
                        raise ManagementError("access_request_pending")
                    row.state = "CANCELLED"
                row.version += 1
            after = state(row)
            s.add(
                EmploymentEvent(
                    case_id=row.id,
                    request_id=request_id,
                    request_hash=fingerprint,
                    actor_id=actor.account_id,
                    actor_name=actor.display_name,
                    action=action,
                    note=note,
                    before=json.dumps(before, sort_keys=True),
                    after=json.dumps(
                        {**after, "employment": self.employment_state(person)}, sort_keys=True
                    ),
                )
            )
            s.commit()
            return {"entity_id": row.id, **after}

    @staticmethod
    def employment_state(person):
        return {
            k: getattr(person, k)
            for k in ("active", "version", "department_id", "job_title_id", "manager_id")
        }

    def access_resolved(self, s, row, person):
        account = person.account
        if row.kind == "ONBOARDING":
            if (
                not account
                or account.issuer != row.issuer
                or not account.active
                or not person.active
                or len(account.grants) != 1
                or s.scalar(
                    select(AccountProvisioning.id)
                    .where(
                        AccountProvisioning.account_id == account.id,
                        AccountProvisioning.state != "COMPLETE",
                    )
                    .limit(1)
                )
            ):
                raise ManagementError("provisioning_incomplete")
        elif row.kind == "OFFBOARDING" and account:
            verified = s.scalar(
                select(AccountAudit)
                .where(
                    AccountAudit.target_id == account.id,
                    AccountAudit.action.in_(["ACTIVATE", "DEACTIVATE"]),
                )
                .order_by(AccountAudit.created_at.desc(), AccountAudit.id.desc())
                .limit(1)
            )
            if (
                account.issuer != row.issuer
                or account.active
                or not verified
                or verified.action != "DEACTIVATE"
                or verified.state != "COMPLETE"
            ):
                raise ManagementError("deactivation_incomplete")

    def complete(self, s, identity, row, person, value):
        if value.get("employee_version") != person.version:
            raise ManagementError("stale_employee")
        if row.kind == "TRANSFER":
            if row.employee_version != person.version or not person.active:
                raise ManagementError("stale_employee")
            person.department_id = self.organization._unit(
                s, row.issuer, Department, row.department_id
            )
            person.job_title_id = self.organization._unit(s, row.issuer, JobTitle, row.job_title_id)
            person.manager_id = self.organization._manager(s, row.issuer, person.id, row.manager_id)
            person.version += 1
        else:
            if row.access_state != "RESOLVED":
                raise ManagementError("admin_access_resolution_required")
            self.access_resolved(s, row, person)
            if row.kind == "OFFBOARDING":
                if not self.responsibilities:
                    raise ManagementError("responsibility_service_unavailable", 503)
                outstanding = self.responsibilities(person.id)
                keys = {
                    "owned_projects",
                    "active_tasks",
                    "active_appointments",
                    "reporting_employees",
                }
                if (
                    not isinstance(outstanding, dict)
                    or set(outstanding) != keys
                    or any(type(v) is not int or v < 0 for v in outstanding.values())
                ):
                    raise ManagementError("responsibility_service_unavailable", 503)
                if any(outstanding.values()) or s.scalar(
                    select(func.count())
                    .select_from(EmployeeProfile)
                    .where(
                        EmployeeProfile.issuer == row.issuer,
                        EmployeeProfile.active.is_(True),
                        EmployeeProfile.manager_id == person.id,
                    )
                ):
                    raise ManagementError("handover_incomplete")
                person.active = False
                person.version += 1
