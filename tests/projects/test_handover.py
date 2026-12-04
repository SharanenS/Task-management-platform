from dataclasses import replace
from uuid import uuid4

import pytest
from project_work.handover import HandoverService
from project_work.models import (
    Project,
    ProjectMember,
    ProjectOwnershipChange,
    TaskAssignment,
    WorkTask,
)
from project_work.projects import ProjectError
from sqlalchemy import select

from .test_domain import create
from .test_domain import projects as projects
from .test_domain import setup as setup


def command(project, **values):
    return dict(
        project_id=project["id"],
        version=project["version"],
        request_id=str(uuid4()),
        account_id=str(uuid4()),
        reason="Confirmed ownership handover",
        confirm=True,
        **values,
    )


def candidate(account_id):
    return dict(account_id=account_id, display_name="Next owner", role="MANAGER", active=True)


def test_transfer_changes_current_authority_and_retains_original_baseline(projects):
    service, sessions, owner, *_ = projects
    project, _ = create(service, owner)
    handover = HandoverService(sessions)
    value = command(project)
    handover.transfer(lambda: owner, candidate, value)
    new = replace(owner, account_id=value["account_id"], display_name="Next owner")
    moved = service.detail(lambda: new, project["id"])
    assert moved["owner_id"] == new.account_id and moved["creator_id"] == owner.account_id
    for key in ["calendar_version_id", "approved_deadline", "objectives", "deadline_date"]:
        assert moved[key] == project[key]
    with pytest.raises(ProjectError):
        service.detail(lambda: owner, project["id"])
    with pytest.raises(ProjectError):
        handover.transfer(lambda: owner, candidate, value)
    assert (
        handover.history(lambda: new, project["id"])["changes"][0]["previous_owner_name"]
        == owner.display_name
    )
    with sessions() as s:
        assert len(s.scalars(select(ProjectOwnershipChange)).all()) == 1


@pytest.mark.parametrize("role", ["EMPLOYEE", "HR"])
def test_hr_and_employee_cannot_transfer_or_read_handover_details(projects, role):
    service, sessions, owner, *_ = projects
    project, _ = create(service, owner)
    denied = replace(owner, role=role)
    for work in [
        lambda: HandoverService(sessions).transfer(lambda: denied, candidate, command(project)),
        lambda: HandoverService(sessions).history(lambda: denied, project["id"]),
    ]:
        with pytest.raises(ProjectError) as error:
            work()
        assert error.value.status == 403


def test_unrelated_manager_and_foreign_issuer_have_no_handover_authority(projects):
    service, sessions, owner, *_ = projects
    project, _ = create(service, owner)
    for actor in [
        replace(owner, account_id=str(uuid4())),
        replace(owner, issuer="https://other.invalid", role="ADMIN"),
    ]:
        with pytest.raises(ProjectError):
            HandoverService(sessions).transfer(lambda: actor, candidate, command(project))
    with sessions() as s:
        assert not s.scalars(select(ProjectOwnershipChange)).all()


@pytest.mark.parametrize(
    "changes",
    [{"active": False}, {"role": "EMPLOYEE"}, {"role": "HR"}, {"account_id": str(uuid4())}],
)
def test_target_must_be_exact_active_manager_or_admin(projects, changes):
    service, sessions, owner, *_ = projects
    project, _ = create(service, owner)
    with pytest.raises(ProjectError) as error:
        HandoverService(sessions).transfer(
            lambda: owner, lambda id: {**candidate(id), **changes}, command(project)
        )
    assert error.value.code == "ineligible_project_owner"
    with sessions() as s:
        assert s.get(Project, project["id"]).owner_id == owner.account_id


def test_admin_replay_stale_version_and_changed_payload(projects):
    service, sessions, owner, *_ = projects
    project, _ = create(service, owner)
    admin = replace(owner, role="ADMIN", account_id=str(uuid4()))
    handover = HandoverService(sessions)
    value = command(project)
    assert handover.transfer(lambda: admin, candidate, value) == handover.transfer(
        lambda: admin, candidate, value
    )
    with pytest.raises(ProjectError):
        handover.transfer(lambda: admin, candidate, {**value, "reason": "Different"})
    with pytest.raises(ProjectError) as error:
        handover.transfer(lambda: admin, candidate, command(project))
    assert error.value.code == "stale_project"
    with sessions() as s:
        assert len(s.scalars(select(ProjectOwnershipChange)).all()) == 1


def test_responsibility_projection_counts_only_current_scoped_work(projects):
    service, sessions, owner, *_ = projects
    project, _ = create(service, owner)
    account_id = owner.account_id
    with sessions() as s:
        s.add(
            ProjectMember(
                issuer=owner.issuer,
                project_id=project["id"],
                account_id=account_id,
                display_name="Employee",
                responsibility="LEADER",
                duties="Private",
                active=True,
            )
        )
        for status, ended in [
            ("PENDING", False),
            ("COMPLETED", False),
            ("CANCELLED", False),
            ("IN_PROGRESS", True),
        ]:
            task = WorkTask(
                project_id=project["id"],
                title="Private title",
                instructions="Private instructions",
                acceptance_criteria="Private criteria",
                status=status,
                version=1,
                creator_id=account_id,
            )
            s.add(task)
            s.flush()
            from datetime import UTC, datetime

            s.add(
                TaskAssignment(
                    task_id=task.id,
                    account_id=account_id,
                    display_name="Employee",
                    actor_id=account_id,
                    ended_at=datetime.now(UTC) if ended else None,
                )
            )
        s.commit()
    hr = replace(owner, role="HR", account_id=str(uuid4()))
    counts = HandoverService(sessions).responsibilities(lambda: hr, account_id)
    assert counts == dict(owned_projects=1, active_tasks=1, active_appointments=1)
    assert "Private" not in str(counts)
    with pytest.raises(ProjectError):
        HandoverService(sessions).responsibilities(lambda: owner, account_id)
    assert HandoverService(sessions).responsibilities(lambda: hr, None) == dict(
        owned_projects=0, active_tasks=0, active_appointments=0
    )
