import json
from uuid import uuid4

import pytest
from people.access import AccessDenied
from people.lifecycle import EmploymentLifecycle
from people.management import ManagementError
from people.models import (
    Account,
    AccountAudit,
    CompanyRoleGrant,
    Department,
    EmployeeProfile,
    EmploymentCase,
    EmploymentEvent,
)
from sqlalchemy import select
from test_access import provision
from test_access import sessions as sessions


@pytest.fixture
def lifecycle(sessions):
    with sessions() as s:
        hr = provision(s, role="HR")
        admin = provision(s, role="ADMIN")
        person = EmployeeProfile(
            issuer=hr.issuer, display_name="New colleague", active=True, version=1
        )
        s.add(person)
        s.commit()
        employee_id = person.id
    counts = dict(owned_projects=0, active_tasks=0, active_appointments=0, reporting_employees=0)
    return (
        EmploymentLifecycle(sessions, lambda _: dict(counts)),
        sessions,
        hr,
        admin,
        employee_id,
        counts,
    )


def change(service, actor, action="OPEN", **fields):
    return service.change(
        actor,
        {
            "request_id": str(uuid4()),
            "action": action,
            "confirm": True,
            "reason": "Confirmed employment coordination",
            **fields,
        },
    )


def opened(data, kind="ONBOARDING", **fields):
    service, _, hr, _, employee_id, _ = data
    return change(service, hr, employee_id=employee_id, employee_version=1, kind=kind, **fields)


def advance(data, row, action, actor=None, **fields):
    service, _, hr, *_ = data
    return change(
        service, actor or hr, action, case_id=row["entity_id"], version=row["version"], **fields
    )


def test_onboarding_admin_resolution_and_history_do_not_provision_or_grant(lifecycle):
    service, sessions, hr, admin, employee_id, _ = lifecycle
    row = opened(lifecycle)
    row = advance(lifecycle, row, "REQUEST_ACCESS")
    with pytest.raises(AccessDenied):
        advance(lifecycle, row, "RESOLVE_ACCESS")
    with pytest.raises(ManagementError) as error:
        advance(lifecycle, row, "RESOLVE_ACCESS", admin)
    assert error.value.code == "provisioning_incomplete"
    with sessions() as s:
        person = s.get(EmployeeProfile, employee_id)
        account = Account(
            issuer=hr.issuer,
            subject=str(uuid4()),
            active=True,
            profile=person,
            grants=[CompanyRoleGrant(role="EMPLOYEE")],
        )
        s.add(account)
        s.commit()
    row = advance(lifecycle, row, "RESOLVE_ACCESS", admin)
    row = advance(lifecycle, row, "COMPLETE", employee_version=1)
    assert row["state"] == "COMPLETE"
    view = service.workspace(hr)["cases"][0]
    assert len(view["history"]) == 4 and view["employee_name"] == "New colleague"
    assert not {"account_id", "subject", "email", "role"} & set(view)
    with sessions() as s:
        assert s.get(EmployeeProfile, employee_id).account.grants[0].role == "EMPLOYEE"


def test_transfer_is_atomic_versioned_and_preserves_application_authority(lifecycle):
    service, sessions, hr, _, employee_id, _ = lifecycle
    with sessions() as s:
        department = Department(
            issuer=hr.issuer,
            name="New department",
            normalized_name="new department",
            active=True,
            version=1,
        )
        s.add(department)
        s.commit()
        department_id = department.id
    row = opened(lifecycle, "TRANSFER", department_id=department_id)
    done = advance(lifecycle, row, "COMPLETE", employee_version=1)
    assert done["state"] == "COMPLETE"
    with sessions() as s:
        person = s.get(EmployeeProfile, employee_id)
        assert (
            person.department_id == department_id
            and person.version == 2
            and person.account_id is None
        )
        event = s.scalar(select(EmploymentEvent).where(EmploymentEvent.action == "COMPLETE"))
        assert json.loads(event.before)["employment"]["department_id"] is None
        assert json.loads(event.after)["employment"]["department_id"] == department_id


@pytest.mark.parametrize(
    "key", ["owned_projects", "active_tasks", "active_appointments", "reporting_employees"]
)
def test_offboarding_requires_every_handover_count_to_be_zero(lifecycle, key):
    service, sessions, hr, admin, employee_id, counts = lifecycle
    row = opened(lifecycle, "OFFBOARDING")
    row = advance(lifecycle, row, "REQUEST_ACCESS")
    row = advance(lifecycle, row, "RESOLVE_ACCESS", admin)
    counts[key] = 1
    with pytest.raises(ManagementError) as error:
        advance(lifecycle, row, "COMPLETE", employee_version=1)
    assert error.value.code == "handover_incomplete"
    with sessions() as s:
        assert s.get(EmployeeProfile, employee_id).active
    counts[key] = 0
    assert advance(lifecycle, row, "COMPLETE", employee_version=1)["state"] == "COMPLETE"
    with sessions() as s:
        assert not s.get(EmployeeProfile, employee_id).active
        assert len(s.scalars(select(EmploymentEvent)).all()) == 4


def test_offboarding_requires_completed_current_admin_deactivation(lifecycle):
    service, sessions, hr, admin, employee_id, _ = lifecycle
    with sessions() as s:
        person = s.get(EmployeeProfile, employee_id)
        account = Account(
            issuer=hr.issuer,
            subject=str(uuid4()),
            profile=person,
            active=True,
            grants=[CompanyRoleGrant(role="EMPLOYEE")],
        )
        s.add(account)
        s.commit()
        account_id = account.id
        admin_id = s.scalar(select(Account.id).where(Account.subject == admin.subject))
    row = opened(lifecycle, "OFFBOARDING")
    row = advance(lifecycle, row, "REQUEST_ACCESS")
    with pytest.raises(ManagementError) as error:
        advance(lifecycle, row, "RESOLVE_ACCESS", admin)
    assert error.value.code == "deactivation_incomplete"
    with sessions() as s:
        s.get(Account, account_id).active = False
        s.add(
            AccountAudit(
                request_id=str(uuid4()),
                actor_id=admin_id,
                target_id=account_id,
                action="DEACTIVATE",
                state="PENDING",
                before="{}",
                after="{}",
            )
        )
        s.commit()
    with pytest.raises(ManagementError):
        advance(lifecycle, row, "RESOLVE_ACCESS", admin)
    with sessions() as s:
        audit = s.scalar(select(AccountAudit).where(AccountAudit.target_id == account_id))
        audit.state = "COMPLETE"
        s.commit()
    row = advance(lifecycle, row, "RESOLVE_ACCESS", admin)
    with sessions() as s:
        s.get(Account, account_id).active = True
        s.commit()
    with pytest.raises(ManagementError):
        advance(lifecycle, row, "COMPLETE", employee_version=1)


def test_stale_transfer_does_not_overwrite_later_directory_edits(lifecycle):
    service, sessions, _, _, employee_id, _ = lifecycle
    row = opened(lifecycle, "TRANSFER")
    with sessions() as s:
        s.get(EmployeeProfile, employee_id).version += 1
        s.commit()
    with pytest.raises(ManagementError) as error:
        advance(lifecycle, row, "COMPLETE", employee_version=2)
    assert error.value.code == "stale_employee"
    with sessions() as s:
        assert s.get(EmploymentCase, row["entity_id"]).state == "OPEN"


@pytest.mark.parametrize("role", ["EMPLOYEE", "MANAGER", None])
def test_current_non_hr_admin_roles_cannot_read_or_write(lifecycle, role):
    service, sessions, _, _, employee_id, _ = lifecycle
    with sessions() as s:
        actor = provision(s, role=role)
    with pytest.raises(AccessDenied):
        service.workspace(actor)
    with pytest.raises(AccessDenied):
        change(service, actor, employee_id=employee_id, employee_version=1, kind="ONBOARDING")


def test_idempotency_rechecks_current_authority_and_rejects_changed_intent(lifecycle):
    service, sessions, hr, _, employee_id, _ = lifecycle
    command = dict(
        request_id=str(uuid4()),
        action="OPEN",
        kind="ONBOARDING",
        employee_id=employee_id,
        employee_version=1,
        reason="Coordination",
        confirm=True,
    )
    result = service.change(hr, command)
    assert service.change(hr, command) == result
    with pytest.raises(ManagementError):
        service.change(hr, {**command, "reason": "Different"})
    with sessions() as s:
        account = s.scalar(select(Account).where(Account.subject == hr.subject))
        account.grants[0].role = "EMPLOYEE"
        s.commit()
    with pytest.raises(AccessDenied):
        service.change(hr, command)
    with sessions() as s:
        assert len(s.scalars(select(EmploymentEvent)).all()) == 1


@pytest.mark.parametrize(
    "field,value",
    [("confirm", False), ("employee_version", True), ("reason", ""), ("account_id", str(uuid4()))],
)
def test_strict_confirmation_versions_notes_and_no_account_commands(lifecycle, field, value):
    service, _, hr, _, employee_id, _ = lifecycle
    command = dict(
        request_id=str(uuid4()),
        action="OPEN",
        kind="ONBOARDING",
        employee_id=employee_id,
        employee_version=1,
        reason="Coordination",
        confirm=True,
    )
    with pytest.raises(ManagementError):
        service.change(hr, {**command, field: value})


def test_duplicate_cases_declined_requests_and_cancelled_history(lifecycle):
    row = opened(lifecycle)
    with pytest.raises(ManagementError):
        opened(lifecycle, "OFFBOARDING")
    row = advance(lifecycle, row, "REQUEST_ACCESS")
    with pytest.raises(ManagementError):
        advance(lifecycle, row, "CANCEL")
    row = advance(lifecycle, row, "DECLINE_ACCESS", lifecycle[3])
    row = advance(lifecycle, row, "CANCEL")
    assert row["state"] == "CANCELLED"
    assert lifecycle[0].workspace(lifecycle[2])["cases"][0]["history"]
