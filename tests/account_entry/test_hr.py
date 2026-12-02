import json
from dataclasses import replace
from uuid import uuid4

import pytest
from people.access import AccessDenied
from people.hr import HrEmployment
from people.management import ManagementError
from people.models import Account, EmployeeProfile, OrganizationAudit
from people.organization import OrganizationManagement
from sqlalchemy import select
from test_access import provision
from test_access import sessions as sessions


def command(action="EMPLOYEE_CREATE", **values):
    return {
        "request_id": str(uuid4()),
        "action": action,
        "confirm": True,
        "name": "Directory person",
        **values,
    }


@pytest.fixture
def hr(sessions):
    with sessions() as s:
        identity = provision(s, role="HR")
    return HrEmployment(sessions), sessions, identity


def test_basic_edit_replay_history_and_roles_are_separate(hr):
    service, sessions, identity = hr
    with sessions() as s:
        before = [
            (a.id, a.subject, a.active, [(g.role) for g in a.grants])
            for a in s.scalars(select(Account))
        ]
    department = service.change(identity, command("UNIT_CREATE", kind="DEPARTMENT", name="Design"))[
        "entity_id"
    ]
    value = command(department_id=department)
    result = service.change(identity, value)
    assert service.change(identity, value) == result
    person = service.employee(identity, result["entity_id"])
    assert person["department_name"] == "Design"
    service.change(
        identity,
        command(
            "EMPLOYEE_UPDATE",
            entity_id=person["id"],
            version=person["version"],
            name="Updated person",
            department_id=department,
        ),
    )
    with pytest.raises(ManagementError) as failure:
        service.change(
            identity,
            command(
                "EMPLOYEE_UPDATE", entity_id=person["id"], version=person["version"], name="Stale"
            ),
        )
    assert failure.value.code == "stale_employee"
    with sessions() as s:
        assert before == [
            (a.id, a.subject, a.active, [(g.role) for g in a.grants])
            for a in s.scalars(select(Account))
        ]
        assert s.get(EmployeeProfile, person["id"]).account_id is None
        assert len(s.scalars(select(OrganizationAudit)).all()) == 3
    serialized = json.dumps(service.workspace(identity))
    assert all(a[0] not in serialized and a[1] not in serialized for a in before)
    assert not {
        "account_id",
        "company_role",
        "email",
        "subject",
        "available_accounts",
        "unlinked_employees",
    } & set(service.workspace(identity))
    assert set(person) == {
        "id",
        "display_name",
        "version",
        "active",
        "department_id",
        "department_name",
        "job_title_id",
        "job_title_name",
        "manager_id",
        "manager_name",
    }


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "EMPLOYEE"])
def test_other_roles_cannot_claim_hr_or_inject_actor_role(hr, role):
    service, sessions, _ = hr
    with sessions() as s:
        other = provision(s, role=role)
    for action in [lambda: service.workspace(other), lambda: service.change(other, command())]:
        with pytest.raises(AccessDenied):
            action()


@pytest.mark.parametrize(
    "field", ["account_id", "role", "company_roles", "email", "subject", "password", "notes"]
)
def test_private_and_authority_fields_are_rejected(hr, field):
    service, _, identity = hr
    with pytest.raises(ManagementError) as error:
        service.change(identity, command(**{field: "forged"}))
    assert error.value.code == "invalid_hr_command"


def test_hr_cannot_link_or_change_employee_access_state(hr):
    service, _, identity = hr
    for value in [command("ACCOUNT_LINK"), command(active=False), command(kind="ADMIN")]:
        with pytest.raises(ManagementError) as error:
            service.change(identity, value)
        assert error.value.code == "invalid_hr_command"
    with pytest.raises(AccessDenied):
        OrganizationManagement(service.sessions, None).workspace(identity)


def test_confirmation_and_reporting_cycles_and_structure_usage(hr):
    service, _, identity = hr
    with pytest.raises(ManagementError) as error:
        service.change(identity, command(confirm=False))
    assert error.value.code == "confirmation_required"
    unit = service.change(identity, command("UNIT_CREATE", kind="JOB_TITLE", name="Analyst"))[
        "entity_id"
    ]
    first = service.change(identity, command(name="First", job_title_id=unit))["entity_id"]
    second = service.change(identity, command(name="Second", manager_id=first))["entity_id"]
    with pytest.raises(ManagementError) as error:
        service.change(
            identity, command("EMPLOYEE_UPDATE", entity_id=first, version=1, manager_id=second)
        )
    assert error.value.code == "reporting_cycle"
    with pytest.raises(ManagementError) as error:
        service.change(
            identity,
            command(
                "UNIT_UPDATE",
                kind="JOB_TITLE",
                entity_id=unit,
                version=1,
                active=False,
                name="Analyst",
            ),
        )
    assert error.value.code == "structure_in_use"


@pytest.mark.parametrize("change", ["account", "profile", "role"])
def test_current_revocation_blocks_reads_writes_and_replay(hr, change):
    service, sessions, identity = hr
    value = command()
    service.change(identity, value)
    with sessions() as s:
        account = s.scalar(select(Account).where(Account.subject == identity.subject))
        if change == "account":
            account.active = False
        elif change == "profile":
            account.profile.active = False
        else:
            account.grants[0].role = "EMPLOYEE"
        s.commit()
    for action in [lambda: service.workspace(identity), lambda: service.change(identity, value)]:
        with pytest.raises(AccessDenied):
            action()


def test_cross_issuer_records_and_history_are_not_exposed(hr):
    service, sessions, identity = hr
    person = service.change(identity, command())["entity_id"]
    foreign = replace(identity, issuer="https://foreign.invalid")
    with pytest.raises(AccessDenied):
        service.employee(foreign, person)
    with sessions() as s:
        row = EmployeeProfile(
            issuer=foreign.issuer, display_name="Foreign private name", active=True
        )
        s.add(row)
        s.commit()
        foreign_id = row.id
    with pytest.raises(ManagementError) as error:
        service.employee(identity, foreign_id)
    assert error.value.code == "employee_not_found"
    assert "Foreign private name" not in json.dumps(service.workspace(identity))


def test_pages_filter_before_projection_and_choices_are_bounded(hr):
    service, _, identity = hr
    for i in range(28):
        service.change(identity, command(name=f"Owned Person {i:02}"))
    value = service.workspace(identity, search="Owned Person")
    assert len(value["employees"]) == 25 and value["has_more"]
    assert len(value["manager_options"]) == 25 and value["has_more_choices"]
    assert len(service.workspace(identity, page=1, search="Owned Person")["employees"]) == 3
    assert len(value["history"]) == 25 and value["has_more_history"]
    assert service.workspace(identity, search="_%%")["employees"] == []


def test_account_association_events_are_filtered_before_hr_history_limit(hr):
    service, sessions, identity = hr
    service.change(identity, command())
    with sessions() as s:
        actor = s.scalar(select(Account).where(Account.subject == identity.subject))
        for _ in range(28):
            s.add(
                OrganizationAudit(
                    issuer=identity.issuer,
                    request_id=str(uuid4()),
                    actor_id=actor.id,
                    entity_id=str(uuid4()),
                    entity_kind="EMPLOYEE",
                    action="ACCOUNT_LINK",
                    intent_hash="x" * 64,
                    before="{}",
                    after=json.dumps(
                        {"account_id": actor.id, "display_name": "Private association event"}
                    ),
                )
            )
        s.commit()
    value = service.workspace(identity)
    assert len(value["history"]) == 1 and not value["has_more_history"]
    assert "Private association event" not in json.dumps(value)


def test_shared_command_instance_cannot_expose_admin_reads_or_account_linking(hr):
    service, _, identity = hr
    with pytest.raises(AccessDenied):
        service.commands.workspace(identity)
    value = command("ACCOUNT_LINK")
    value.pop("confirm")
    with pytest.raises(AccessDenied):
        service.commands.change(identity, value)
