import json
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from project_work.models import ProjectMember, TaskAssignment, TaskExecution, WorkTask
from project_work.projects import ProjectError
from project_work.reporting import WorkReporting
from sqlalchemy import select

from .test_domain import projects as projects
from .test_domain import setup as setup
from .test_reviews import prepared


def report_fixture(projects):
    _, sessions, owner, leader, employee, peer, project, task = prepared(projects)
    return (
        WorkReporting(sessions, lambda: datetime(2026, 1, 6, 12, tzinfo=UTC)),
        sessions,
        owner,
        leader,
        employee,
        peer,
        project,
        task,
    )


def test_status_totals_and_confirmed_timeline_preserve_missing_progress(projects):
    service, _, owner, _, employee, peer, project, _ = report_fixture(projects)
    data = service.snapshot(lambda: employee)
    assert data["scope"] == "PERSONAL"
    assert data["metrics"][0]["value"] == sum(r["value"] for r in data["distribution"]) == 1
    assert data["rows"][0]["cells"][4] and data["rows"][0]["cells"][5]
    assert data["rows"][0]["cells"][6] == ""
    assert len(data["trend"]) == 7 and sum(r["value"] for r in data["trend"]) == 0
    assert service.snapshot(lambda: peer)["rows"] == []
    assert service.snapshot(lambda: owner, project["id"])["scope"] == "TEAM"


def test_leader_global_report_is_personal_but_explicit_team_report_is_authorized(projects):
    service, _, _, leader, _, _, project, _ = report_fixture(projects)
    assert service.snapshot(lambda: leader)["rows"] == []
    assert len(service.snapshot(lambda: leader, project["id"])["rows"]) == 1


def test_private_peer_changes_cannot_influence_personal_report_or_guard(projects):
    service, sessions, _, leader, employee, peer, project, _ = report_fixture(projects)
    before = service.snapshot(lambda: employee)
    with sessions() as s, s.begin():
        row = WorkTask(
            project_id=project["id"],
            creator_id=leader.account_id,
            title="PRIVATE PEER",
            instructions="SECRET",
            acceptance_criteria="SECRET",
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
                task_id=row.id, progress=72, blocker="SECRET", started_at=datetime.now(UTC)
            )
        )
    assert service.snapshot(lambda: employee) == before
    assert "PRIVATE PEER" not in json.dumps(before) and "SECRET" not in json.dumps(before)


def test_revocation_and_reassignment_change_export_permission_fingerprint(projects):
    service, sessions, _, leader, employee, peer, project, task = report_fixture(projects)
    before = service.snapshot(lambda: employee)["guard"]
    with sessions() as s, s.begin():
        assignment = s.scalar(
            select(TaskAssignment).where(TaskAssignment.task_id == task["task_id"])
        )
        assignment.account_id = peer.account_id
    assert service.snapshot(lambda: employee)["guard"] != before
    team = service.snapshot(lambda: leader, project["id"])["guard"]
    with sessions() as s, s.begin():
        member = s.scalar(
            select(ProjectMember).where(ProjectMember.account_id == leader.account_id)
        )
        member.responsibility = "CONTRIBUTOR"
    assert service.snapshot(lambda: leader, project["id"])["guard"] != team


@pytest.mark.parametrize("role", ["HR", "UNKNOWN"])
def test_hr_or_unknown_company_role_never_grants_work_reporting(projects, role):
    service, _, owner, *_ = report_fixture(projects)
    with pytest.raises(ProjectError):
        service.snapshot(lambda: replace(owner, role=role))


def test_unrelated_manager_and_cross_issuer_cannot_aggregate_project(projects):
    service, _, owner, _, _, _, project, _ = report_fixture(projects)
    outsider = replace(owner, account_id=str(uuid4()), role="MANAGER")
    assert service.snapshot(lambda: outsider)["rows"] == []
    with pytest.raises(ProjectError):
        service.snapshot(lambda: outsider, project["id"])
    with pytest.raises(ProjectError):
        service.snapshot(lambda: replace(owner, issuer="https://other.example"), project["id"])


def test_completion_trend_uses_real_authorized_utc_completion_dates(projects):
    service, sessions, _, _, employee, _, _, task = report_fixture(projects)
    with sessions() as s, s.begin():
        s.get(WorkTask, task["task_id"]).status = "COMPLETED"
        s.add(
            TaskExecution(
                task_id=task["task_id"],
                progress=100,
                started_at=datetime(2026, 1, 5, tzinfo=UTC),
                completed_at=datetime(2026, 1, 6, 10, tzinfo=UTC),
            )
        )
    report = service.snapshot(lambda: employee)
    assert report["metrics"][1]["value"] == 1
    assert report["trend"][-1] == {"label": "2026-01-06", "value": 1}
