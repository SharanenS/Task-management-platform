"""HR employment-only projections; account authority stays with administrators."""

import json

from sqlalchemy import func, select

from .management import ManagementError, identifier, management_session
from .models import Account, Department, EmployeeProfile, JobTitle, OrganizationAudit
from .organization import OrganizationManagement

HR_ROLES = frozenset({"HR"})
HR_ACTIONS = frozenset({"UNIT_CREATE", "UNIT_UPDATE", "EMPLOYEE_CREATE", "EMPLOYEE_UPDATE"})


def page_number(value):
    if type(value) is not int or not 0 <= value <= 10000:
        raise ManagementError("invalid_page", 400)
    return value


def search_term(value):
    if not isinstance(value, str) or len(value) > 100:
        raise ManagementError("invalid_page", 400)
    return value


def unit(row):
    return {"id": row.id, "name": row.name, "active": row.active, "version": row.version}


class HrEmployment:
    def __init__(self, sessions):
        self.sessions = sessions
        # HR cannot reach ACCOUNT_LINK or any provider operation through this facade.
        self.commands = OrganizationManagement(sessions, None, allowed_roles=HR_ROLES)

    def basic(self, session, row):
        def reference(model, key):
            value = (
                session.scalar(select(model).where(model.id == key, model.issuer == row.issuer))
                if key
                else None
            )
            return (
                (value.id, value.display_name if model is EmployeeProfile else value.name)
                if value
                else (None, None)
            )

        department_id, department_name = reference(Department, row.department_id)
        title_id, title_name = reference(JobTitle, row.job_title_id)
        manager_id, manager_name = reference(EmployeeProfile, row.manager_id)
        return {
            "id": row.id,
            "display_name": row.display_name,
            "active": row.active,
            "version": row.version,
            "department_id": department_id,
            "department_name": department_name,
            "job_title_id": title_id,
            "job_title_name": title_name,
            "manager_id": manager_id,
            "manager_name": manager_name,
        }

    def employee(self, identity, employee_id):
        with management_session(self.sessions, identity, allowed_roles=HR_ROLES) as (s, _):
            row = s.scalar(
                select(EmployeeProfile).where(
                    EmployeeProfile.id == identifier(employee_id),
                    EmployeeProfile.issuer == identity.issuer,
                )
            )
            if not row:
                raise ManagementError("employee_not_found", 404)
            return self.basic(s, row)

    def workspace(self, identity, page=0, search="", choice_page=0, choice_search="", unit_page=0):
        page, choice_page, unit_page = map(page_number, (page, choice_page, unit_page))
        search, choice_search = search_term(search), search_term(choice_search)
        with management_session(self.sessions, identity, allowed_roles=HR_ROLES) as (s, _):
            employees = s.scalars(
                select(EmployeeProfile)
                .where(
                    EmployeeProfile.issuer == identity.issuer,
                    func.lower(EmployeeProfile.display_name).contains(
                        search.lower(), autoescape=True
                    ),
                )
                .order_by(EmployeeProfile.display_name, EmployeeProfile.id)
                .offset(page * 25)
                .limit(26)
            ).all()
            choices = s.scalars(
                select(EmployeeProfile)
                .where(
                    EmployeeProfile.issuer == identity.issuer,
                    EmployeeProfile.active.is_(True),
                    func.lower(EmployeeProfile.display_name).contains(
                        choice_search.lower(), autoescape=True
                    ),
                )
                .order_by(EmployeeProfile.display_name, EmployeeProfile.id)
                .offset(choice_page * 25)
                .limit(26)
            ).all()

            def units(model):
                return s.scalars(
                    select(model)
                    .where(model.issuer == identity.issuer)
                    .order_by(model.normalized_name, model.id)
                    .offset(unit_page * 25)
                    .limit(26)
                ).all()

            departments, titles = units(Department), units(JobTitle)
            history = s.scalars(
                select(OrganizationAudit)
                .where(
                    OrganizationAudit.issuer == identity.issuer,
                    OrganizationAudit.action.in_(HR_ACTIONS),
                )
                .order_by(OrganizationAudit.created_at.desc(), OrganizationAudit.id.desc())
                .limit(26)
            ).all()

            def actor_name(row):
                actor = s.scalar(
                    select(Account).where(
                        Account.id == row.actor_id, Account.issuer == identity.issuer
                    )
                )
                return (
                    actor.profile.display_name
                    if actor and actor.profile and actor.profile.issuer == identity.issuer
                    else "Authorized editor"
                )

            return {
                "employees": [self.basic(s, e) for e in employees[:25]],
                "has_more": len(employees) > 25,
                "departments": [unit(d) for d in departments[:25]],
                "job_titles": [unit(t) for t in titles[:25]],
                "has_more_units": len(departments) > 25 or len(titles) > 25,
                "manager_options": [
                    {"id": e.id, "display_name": e.display_name} for e in choices[:25]
                ],
                "has_more_choices": len(choices) > 25,
                "history": [
                    {
                        "id": h.id,
                        "action": h.action,
                        "entity_kind": h.entity_kind,
                        "entity_name": json.loads(h.after).get(
                            "name", json.loads(h.after).get("display_name", "Employee")
                        ),
                        "actor_name": actor_name(h),
                        "created_at": h.created_at.isoformat(),
                    }
                    for h in history[:25]
                ],
                "has_more_history": len(history) > 25,
            }

    def change(self, identity, value):
        fields = {
            "request_id",
            "confirm",
            "action",
            "entity_id",
            "kind",
            "name",
            "version",
            "active",
            "department_id",
            "job_title_id",
            "manager_id",
        }
        if (
            not isinstance(value, dict)
            or set(value) - fields
            or value.get("action") not in HR_ACTIONS
        ):
            raise ManagementError("invalid_hr_command", 400)
        if value.get("confirm") is not True:
            raise ManagementError("confirmation_required", 400)
        employee = value["action"].startswith("EMPLOYEE_")
        if employee and (value.get("active") is not None or value.get("kind") is not None):
            raise ManagementError("invalid_hr_command", 400)
        if not employee and any(
            value.get(k) is not None for k in ("department_id", "job_title_id", "manager_id")
        ):
            raise ManagementError("invalid_hr_command", 400)
        try:
            return self.commands.change(
                identity, {k: v for k, v in value.items() if k != "confirm"}
            )
        except ManagementError as error:
            # No account-link/provisioning state is exposed through the HR boundary.
            if error.code in {"employee_provisioning_pending", "invalid_account_association"}:
                raise ManagementError("employee_edit_unavailable") from None
            raise
