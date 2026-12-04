import json
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from project_work.models import (
    ProjectMember,
    TaskAssignment,
    TaskExecution,
    TaskSchedule,
    WorkTask,
)
from project_work.personal_work import PersonalWorkService
from project_work.projects import ProjectError
from sqlalchemy import select

from .test_domain import projects as projects
from .test_domain import setup as setup
from .test_reviews import prepared
from .test_tasks import directory


def fixture(projects):
    reviews, sessions, owner, leader, employee, peer, project, task = prepared(projects)
    return (
        PersonalWorkService(sessions, lambda: datetime(2026, 1, 6, 12, tzinfo=UTC)),
        sessions,
        owner,
        leader,
        employee,
        peer,
        project,
        task,
    )


def test_own_task_schedule_readiness_and_original_are_personal(projects):
    service, sessions, _, _, employee, _, project, task = fixture(projects)
    value = service.workspace(lambda: employee, directory, project["id"])
    assert len(value["tasks"]) == 1
    own = value["tasks"][0]
    assert own["instructions"] == "Private instructions"
    assert own["readiness"] == "READY"
    assert own["duration"] == 3
    assert own["due_at"] == own["original_due_at"]
    assert own["progress"] is None
    assert (
        service.detail(lambda: employee, directory, project["id"], task["task_id"])["task"] == own
    )
    with sessions() as s:
        assert s.get(WorkTask, task["task_id"]).status == "PENDING"


def test_colleague_and_dependency_shapes_contain_only_public_fields(projects):
    service, sessions, _, leader, employee, peer, project, task = fixture(projects)
    with sessions() as s, s.begin():
        row = WorkTask(
            project_id=project["id"],
            creator_id=leader.account_id,
            title="Peer title",
            instructions="PRIVATE PEER INSTRUCTIONS",
            acceptance_criteria="PRIVATE PEER ACCEPTANCE",
        )
        s.add(row)
        s.flush()
        s.add(
            TaskAssignment(
                task_id=row.id,
                account_id=peer.account_id,
                display_name="Peer",
                actor_id=leader.account_id,
            )
        )
        s.add(
            TaskExecution(
                task_id=row.id, progress=42, blocker="PRIVATE BLOCKER", started_at=datetime.now(UTC)
            )
        )
        row_id = row.id
    value = service.workspace(lambda: employee, directory, project["id"])
    assert value["colleagues"] == [
        {"id": row_id, "title": "Peer title", "assignee_name": "Peer", "status": "PENDING"}
    ]
    assert "PRIVATE" not in json.dumps(value)
    with pytest.raises(ProjectError, match="personal_task_not_found"):
        service.detail(lambda: employee, directory, project["id"], row_id)
    # Even an appointed leader's personal view contains only that leader's own private work.
    assert service.workspace(lambda: leader, directory, project["id"])["tasks"] == []
    assert set(service.workspace(lambda: leader, directory, project["id"])["colleagues"][0]) == {
        "id",
        "title",
        "assignee_name",
        "status",
    }


def test_private_peer_changes_do_not_change_public_pages_or_personal_counts(projects):
    service, sessions, _, _, employee, peer, project, _ = fixture(projects)
    before = service.workspace(lambda: peer, directory, project["id"])
    with sessions() as s, s.begin():
        task = s.scalar(select(WorkTask).where(WorkTask.project_id == project["id"]))
        task.instructions = "Changed PRIVATE notes"
        plan = s.get(TaskSchedule, task.id)
        plan.duration = 22
        plan.requested_start = "2030-01-01"
    after = service.workspace(lambda: peer, directory, project["id"])
    assert before == after
    assert after["tasks"] == [] and not after["has_more"]


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "HR"])
def test_company_roles_do_not_grant_a_personal_employee_view(projects, role):
    service, _, owner, _, _, _, project, _ = fixture(projects)
    with pytest.raises(ProjectError):
        service.workspace(lambda: replace(owner, role=role), directory, project["id"])


@pytest.mark.parametrize("change_kind", ["membership", "role", "issuer", "unrelated_project"])
def test_current_membership_tenant_role_and_project_are_required(projects, change_kind):
    service, sessions, _, _, employee, _, project, task = fixture(projects)
    target = project["id"]
    if change_kind == "membership":
        with sessions() as s, s.begin():
            s.scalar(
                select(ProjectMember).where(ProjectMember.account_id == employee.account_id)
            ).active = False
    elif change_kind == "role":
        employee = replace(employee, role="HR")
    elif change_kind == "issuer":
        employee = replace(employee, issuer="https://unrelated.invalid")
    else:
        target = str(uuid4())
    with pytest.raises(ProjectError):
        service.workspace(lambda: employee, directory, target)
    with pytest.raises(ProjectError):
        service.detail(lambda: employee, directory, target, task["task_id"])


def test_reassignment_immediately_removes_own_private_detail(projects):
    service, sessions, _, leader, employee, peer, project, task = fixture(projects)
    with sessions() as s, s.begin():
        s.scalar(
            select(TaskAssignment).where(TaskAssignment.task_id == task["task_id"])
        ).account_id = peer.account_id
    assert service.workspace(lambda: employee, directory, project["id"])["tasks"] == []
    with pytest.raises(ProjectError):
        service.detail(lambda: employee, directory, project["id"], task["task_id"])
    assert (
        service.detail(lambda: peer, directory, project["id"], task["task_id"])["task"][
            "instructions"
        ]
        == "Private instructions"
    )


@pytest.mark.parametrize("page", [-1, True, 10001, "0"])
def test_private_filter_and_pagination_inputs_fail_closed(projects, page):
    service, _, _, _, employee, _, project, _ = fixture(projects)
    with pytest.raises(ProjectError, match="invalid_page"):
        service.workspace(lambda: employee, directory, project["id"], page)
    with pytest.raises(ProjectError, match="invalid_page"):
        service.workspace(lambda: employee, directory, project["id"], colleague_page=page)


def test_personal_and_public_pagination_are_separate_and_use_public_order(projects):
    service, sessions, _, leader, employee, peer, project, _ = fixture(projects)
    with sessions() as session, session.begin():
        for target in (employee, peer):
            for i in range(27):
                task = WorkTask(
                    project_id=project["id"],
                    creator_id=leader.account_id,
                    title=f"Page task {i:02d}",
                    instructions="Secret",
                    acceptance_criteria="Secret",
                )
                session.add(task)
                session.flush()
                session.add(
                    TaskAssignment(
                        task_id=task.id,
                        account_id=target.account_id,
                        display_name=target.display_name,
                        actor_id=leader.account_id,
                    )
                )
    first = service.workspace(lambda: employee, directory, project["id"])
    second = service.workspace(lambda: employee, directory, project["id"], 1, 1)
    assert len(first["tasks"]) == len(first["colleagues"]) == 25
    assert first["has_more"] and first["has_more_colleagues"]
    assert len(second["tasks"]) == 3 and len(second["colleagues"]) == 2
    assert not second["has_more"] and not second["has_more_colleagues"]
    assert not {t["id"] for t in first["tasks"]} & {t["id"] for t in second["tasks"]}


def test_prerequisite_detail_is_the_same_public_summary_type(projects):
    from project_work.models import TaskDependency

    service, sessions, _, leader, employee, peer, project, task = fixture(projects)
    with sessions() as session, session.begin():
        prerequisite = WorkTask(
            project_id=project["id"],
            creator_id=leader.account_id,
            title="Prerequisite",
            instructions="Secret prerequisite",
            acceptance_criteria="Secret acceptance",
        )
        session.add(prerequisite)
        session.flush()
        session.add(
            TaskAssignment(
                task_id=prerequisite.id,
                account_id=peer.account_id,
                display_name=peer.display_name,
                actor_id=leader.account_id,
            )
        )
        session.add(TaskDependency(task_id=task["task_id"], prerequisite_id=prerequisite.id))
    value = service.detail(lambda: employee, directory, project["id"], task["task_id"])["task"]
    assert value["prerequisites"][0]["title"] == "Prerequisite"
    assert set(value["prerequisites"][0]) == {"id", "title", "assignee_name", "status"}
    assert value["readiness"] == "UNASSESSED"
    assert "Secret prerequisite" not in json.dumps(value)


def test_no_appointments_is_empty_without_granting_any_project(projects):
    service, sessions, owner, leader, employee, peer, project, task = fixture(projects)
    assert service.projects(lambda: employee)["projects"][0]["id"] == project["id"]
    with sessions() as session, session.begin():
        session.scalar(
            select(ProjectMember).where(ProjectMember.account_id == employee.account_id)
        ).active = False
    assert service.projects(lambda: employee) == {"projects": [], "has_more": False}
    with pytest.raises(ProjectError):
        service.detail(lambda: employee, directory, project["id"], task["task_id"])
    stranger = replace(employee, account_id=str(uuid4()))
    assert service.projects(lambda: stranger) == {"projects": [], "has_more": False}


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "HR"])
def test_employee_project_list_does_not_accept_other_company_roles(projects, role):
    service, _, owner, *_ = fixture(projects)
    with pytest.raises(ProjectError):
        service.projects(lambda: replace(owner, role=role))


def test_employee_project_search_and_issuer_do_not_cross_membership_scope(projects):
    service, _, _, _, employee, _, project, _ = fixture(projects)
    assert service.projects(lambda: employee, search="Owned")["projects"][0]["id"] == project["id"]
    assert service.projects(lambda: employee, search="%_") == {"projects": [], "has_more": False}
    assert service.projects(lambda: replace(employee, issuer="https://other.invalid")) == {
        "projects": [],
        "has_more": False,
    }
    with pytest.raises(ProjectError):
        service.projects(lambda: employee, page=True)
    with pytest.raises(ProjectError):
        service.projects(lambda: employee, search="x" * 101)


@pytest.mark.parametrize("status", ["IN_PROGRESS", "AWAITING_REVIEW", "COMPLETED"])
def test_existing_execution_progress_does_not_infer_approved_completion(projects, status):
    service, sessions, _, _, employee, peer, project, task = fixture(projects)
    completed = datetime(2026, 1, 6, 12, tzinfo=UTC) if status == "COMPLETED" else None
    with sessions() as session, session.begin():
        session.get(WorkTask, task["task_id"]).status = status
        session.add(
            TaskExecution(
                task_id=task["task_id"],
                progress=100 if status in {"AWAITING_REVIEW", "COMPLETED"} else 35,
                blocker="Private personal blocker",
                started_at=datetime(2026, 1, 5, 12, tzinfo=UTC),
                completed_at=completed,
            )
        )
    value = service.detail(lambda: employee, directory, project["id"], task["task_id"])["task"]
    assert value["progress"] == (100 if status in {"AWAITING_REVIEW", "COMPLETED"} else 35)
    assert value["blocker"] == "Private personal blocker"
    assert value["started_at"] is not None
    assert (value["completed_at"] is not None) == (status == "COMPLETED")
    assert "Private personal blocker" not in json.dumps(
        service.workspace(lambda: peer, directory, project["id"])
    )
