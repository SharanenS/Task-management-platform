import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from project_work.extensions import ExtensionService
from project_work.models import (
    ExtensionAssessment,
    ExtensionDecision,
    ExtensionRequest,
    OwnerDecision,
    OwnerEscalation,
    Project,
    ScheduleChange,
    TaskSchedule,
    WorkTask,
)
from project_work.projects import ProjectError
from sqlalchemy import func, select

from .test_domain import projects as projects
from .test_domain import setup as setup
from .test_reviews import act, prepared
from .test_tasks import change, directory


def fixture(projects, own=False):
    reviews, sessions, owner, leader, target, peer, project, task = prepared(projects, own)
    service = ExtensionService(sessions, reviews.now)
    value = dict(
        project_id=project["id"],
        task_id=task["task_id"],
        project_version=project["version"],
        version=task["version"],
        request_id=str(uuid4()),
        days=2,
        reason="Additional integration work",
        confirm=True,
    )
    receipt = service.request(lambda: target, directory, value)
    return (
        service,
        reviews,
        sessions,
        owner,
        leader,
        target,
        peer,
        project,
        task,
        value,
        receipt,
    )


def assess(f, actor=None):
    service, _, sessions, owner, leader, target, peer, project, task, value, receipt = f
    with sessions() as s:
        p, r = (
            s.get(Project, project["id"]),
            s.get(ExtensionRequest, receipt["extension_id"]),
        )
        command = dict(
            project_id=p.id,
            extension_id=r.id,
            project_version=p.version,
            version=r.version,
            reason="Follow up dependency impact before deciding",
            affected_team="Assigned project team",
            confirm=True,
        )
    service.assess(lambda: actor or leader, directory, command)
    workspace = service.workspace(lambda: actor or leader, directory, project["id"])
    row = next(r for r in workspace["requests"] if r["id"] == receipt["extension_id"])
    return dict(
        project_id=project["id"],
        extension_id=row["id"],
        assessment_id=row["assessment_id"],
        project_version=workspace["project"]["version"],
        version=row["version"],
        request_id=str(uuid4()),
        outcome="APPROVE",
        reason="Reviewed dependency impact",
        self_confirm=False,
        owner_preview_id=None,
        confirm=True,
    )


def test_request_is_pending_preserves_schedule_and_does_not_stop_progress(projects):
    f = fixture(projects)
    (
        service,
        reviews,
        sessions,
        owner,
        leader,
        target,
        peer,
        project,
        task,
        value,
        receipt,
    ) = f
    with sessions() as s:
        plan = s.get(TaskSchedule, task["task_id"])
        original, current = plan.original, plan.current
        project["version"] = s.get(Project, project["id"]).version
    act(reviews, target, project, task)
    act(reviews, target, project, task, "PROGRESS", progress=45)
    assert service.request(lambda: target, directory, value) == receipt
    with sessions() as s:
        assert s.get(TaskSchedule, task["task_id"]).original == original
        assert s.get(TaskSchedule, task["task_id"]).current == current
        assert s.get(ExtensionRequest, receipt["extension_id"]).status == "PENDING"


def test_approval_recalculates_and_retains_original_and_replays_once(projects):
    f = fixture(projects)
    service, _, sessions, _, leader, *_ = f
    task = f[8]
    with sessions() as s:
        original = s.get(TaskSchedule, task["task_id"]).original
    command = assess(f)
    own_view = service.workspace(lambda: f[5], directory, f[7]["id"])["requests"][0]
    assert own_view["forecast_at"] is None and own_view["impact"] is None
    result = service.decide(lambda: leader, directory, command)
    assert service.decide(lambda: leader, directory, command) == result
    with sessions() as s:
        plan = s.get(TaskSchedule, task["task_id"])
        assert plan.original == original and plan.duration == 5
        assert json.loads(plan.current)["due_at"] > json.loads(original)["due_at"]
        assert s.scalar(select(func.count()).select_from(ExtensionDecision)) == 1
        assert s.scalar(select(func.count()).select_from(ScheduleChange)) == 2
        assert s.get(ExtensionRequest, command["extension_id"]).status == "APPROVED"


def test_leader_own_extension_requires_explicit_audited_self_confirmation(projects):
    f = fixture(projects, True)
    service, _, sessions, _, leader, *_ = f
    command = assess(f)
    with pytest.raises(ProjectError, match="explicit_self_extension_required"):
        service.decide(lambda: leader, directory, command)
    service.decide(lambda: leader, directory, {**command, "self_confirm": True})
    with sessions() as s:
        assert s.scalar(select(ExtensionDecision)).self_approval is True


def test_unknown_network_stays_pending_and_cannot_approve(projects):
    f = fixture(projects)
    service, _, sessions, owner, leader, _, peer, project, *_ = f
    with sessions() as s:
        project["version"] = s.get(Project, project["id"]).version
    service.tasks.change(lambda: leader, directory, change(project, peer))
    command = assess(f)
    row = service.workspace(lambda: leader, directory, project["id"])["requests"][0]
    assert row["assessment_state"] == "UNASSESSED" and row["forecast_at"] is None
    assert row["escalation_id"] and row["follow_up"]
    with pytest.raises(ProjectError, match="extension_assessment_required"):
        service.decide(lambda: leader, directory, command)
    with sessions() as s:
        assert s.get(ExtensionRequest, command["extension_id"]).status == "PENDING"
    service.decide(lambda: owner, directory, {**command, "outcome": "REQUEST_REPLAN"})
    with sessions() as s:
        assert s.get(ExtensionRequest, command["extension_id"]).status == "REPLAN_REQUESTED"
        assert s.scalar(select(ExtensionDecision)).schedule_change_id is None


@pytest.mark.parametrize("boundary", ["progress", "membership", "expiry", "project"])
def test_assessment_invalidates_on_current_changes(projects, boundary):
    f = fixture(projects)
    service, reviews, sessions, owner, leader, target, peer, project, task, *_ = f
    command = assess(f)
    if boundary == "expiry":
        service.now = lambda: reviews.now() + timedelta(minutes=11)
        service.owners.now = service.now
    elif boundary == "membership":

        def inactive(ids):
            return [{**r, "active": False} for r in directory(ids)]

        with pytest.raises(ProjectError):
            service.decide(lambda: leader, inactive, command)
        return
    else:
        with sessions() as s, s.begin():
            if boundary == "project":
                s.get(Project, project["id"]).version += 1
            else:
                s.get(WorkTask, task["task_id"]).version += 1
    with pytest.raises(ProjectError, match="stale_extension|extension_assessment_required"):
        service.decide(lambda: leader, directory, command)


def test_beyond_deadline_uses_atomic_owner_contract_and_preserves_baseline(projects):
    f = fixture(projects)
    service, _, sessions, owner, leader, _, _, project, *_ = f
    with sessions() as s, s.begin():
        s.get(Project, project["id"]).approved_deadline = datetime(2026, 1, 7, 11, 30, tzinfo=UTC)
    command = assess(f)
    with pytest.raises(ProjectError, match="owner_deadline_decision_required"):
        service.decide(lambda: leader, directory, command)
    with sessions() as s:
        escalation = s.scalar(select(OwnerEscalation))
        eid, ev = escalation.id, escalation.version
        assert service.owners.workspace(lambda: owner, project["id"])["forecast_at"] is None
    with pytest.raises(ProjectError, match="extension_decision_required"):
        service.owners.decide(lambda: owner, dict(project_id=project["id"], escalation_id=eid))
    command = {**command, "outcome": "REVISE_DEADLINE"}
    preview = service.owners.preview(
        lambda: owner,
        dict(
            project_id=project["id"],
            escalation_id=eid,
            version=ev,
            deadline_date="2026-01-12",
        ),
    )
    command["owner_preview_id"] = preview["id"]
    service.decide(lambda: owner, directory, command)
    with sessions() as s:
        assert s.scalar(select(OwnerDecision)).outcome == "REVISE_DEADLINE"
        assert s.scalar(select(ExtensionDecision)).owner_decision_id
        assert s.get(Project, project["id"]).approved_deadline.day == 7
        assert s.scalar(select(TaskSchedule)).duration == 5


def test_owner_and_schedule_roll_back_together_on_failure(projects, monkeypatch):
    f = fixture(projects)
    service, _, sessions, owner, leader, _, _, project, *_ = f
    with sessions() as s, s.begin():
        s.get(Project, project["id"]).approved_deadline = datetime(2026, 1, 7, 11, 30, tzinfo=UTC)
    command = {**assess(f), "outcome": "ACCEPT_FORECAST_LATE"}

    def unavailable(*args):
        raise ProjectError("revision_unavailable")

    monkeypatch.setattr(service, "apply_schedule", unavailable)
    with pytest.raises(ProjectError, match="revision_unavailable"):
        service.decide(lambda: owner, directory, command)
    with sessions() as s:
        assert s.scalar(select(func.count()).select_from(OwnerDecision)) == 0
        assert s.scalar(select(TaskSchedule)).duration == 3
        assert s.get(ExtensionRequest, command["extension_id"]).status == "PENDING"


def test_peer_cannot_see_assess_or_decide_others_requests(projects):
    f = fixture(projects)
    service, _, sessions, owner, leader, target, peer, project, *_ = f
    command = assess(f)
    assert service.workspace(lambda: peer, directory, project["id"])["requests"] == []
    with pytest.raises(ProjectError, match="extension_decision_denied"):
        service.decide(lambda: peer, directory, command)
    with pytest.raises(ProjectError):
        service.workspace(lambda: replace(owner, account_id=str(uuid4())), directory, project["id"])


@pytest.mark.parametrize("days", [True, 0, -1, 3661, "2"])
def test_request_validation_never_writes_invalid_days(projects, days):
    reviews, sessions, owner, leader, target, peer, project, task = prepared(projects)
    service = ExtensionService(sessions, reviews.now)
    with pytest.raises(ProjectError, match="invalid_extension"):
        service.request(
            lambda: target,
            directory,
            dict(
                project_id=project["id"],
                task_id=task["task_id"],
                project_version=project["version"],
                version=task["version"],
                request_id=str(uuid4()),
                days=days,
                reason="Owned request",
                confirm=True,
            ),
        )


@pytest.mark.parametrize("scope", ["REVIEWS", "EXTENSIONS", "BOTH"])
def test_owner_within_deadline_requires_current_extension_scoped_absence(projects, scope):
    f = fixture(projects)
    service, _, sessions, owner, leader, target, peer, project, *_ = f
    command = assess(f)
    with pytest.raises(ProjectError, match="explicit_fallback_required"):
        service.decide(lambda: owner, directory, command)
    record = service.fallbacks.create(
        lambda: owner,
        {
            "project_id": project["id"],
            "project_version": command["project_version"],
            "request_id": str(uuid4()),
            "leader_id": leader.account_id,
            "scope": scope,
            "reason": "Explicit scoped absence",
            "starts_at": "2026-01-06T00:00:00Z",
            "ends_at": "2026-01-07T00:00:00Z",
            "confirm": True,
        },
    )
    if scope == "REVIEWS":
        with pytest.raises(ProjectError, match="explicit_fallback_required"):
            service.decide(lambda: owner, directory, command)
        return
    result = service.decide(lambda: owner, directory, command)
    assert service.decide(lambda: owner, directory, command) == result
    with sessions() as s:
        decision = s.scalar(select(ExtensionDecision))
        assert decision.fallback_id == record["id"] and not decision.self_approval
    service.fallbacks.revoke(
        lambda: owner,
        {
            "project_id": project["id"],
            "record_id": record["id"],
            "request_id": str(uuid4()),
            "reason": "Leader returned",
            "confirm": True,
        },
    )
    with pytest.raises(ProjectError, match="explicit_fallback_required"):
        service.decide(lambda: owner, directory, command)


def test_two_extension_approvals_cannot_spend_the_same_old_schedule(projects):
    f = fixture(projects)
    service, _, sessions, owner, leader, target, peer, project, task, value, receipt = f
    with sessions() as s:
        project["version"] = s.get(Project, project["id"]).version
    other = service.tasks.change(lambda: leader, directory, change(project, peer))
    scheduling = service.scheduling
    preview = scheduling.preview(
        lambda: leader,
        directory,
        {
            "project_id": project["id"],
            "task_id": other["task_id"],
            "version": other["version"],
            "project_version": other["project_version"],
            "requested_start": "2026-01-07",
            "duration": 1,
            "prerequisites": [],
            "reason": "Parallel path",
        },
    )
    saved = scheduling.commit(
        lambda: leader,
        directory,
        {
            "project_id": project["id"],
            "preview_id": preview["preview_id"],
            "request_id": str(uuid4()),
            "confirm": True,
        },
    )
    with sessions() as s:
        version = s.get(WorkTask, other["task_id"]).version
    second = service.request(
        lambda: peer,
        directory,
        {
            **value,
            "task_id": other["task_id"],
            "project_version": saved["project_version"],
            "version": version,
            "request_id": str(uuid4()),
        },
    )
    first_command = assess(f)
    second_f = (*f[:-1], second)
    second_command = assess(second_f)
    service.decide(lambda: leader, directory, first_command)
    with pytest.raises(ProjectError, match="stale_extension"):
        service.decide(lambda: leader, directory, second_command)


def test_reassessment_retains_old_proposal_and_latest_version_is_deterministic(
    projects,
):
    f = fixture(projects)
    service, _, sessions, owner, leader, *_ = f
    first = assess(f)
    second = assess(f)
    assert first["assessment_id"] != second["assessment_id"]
    with sessions() as s:
        assert s.scalar(select(func.count()).select_from(ExtensionAssessment)) == 2
    with pytest.raises(ProjectError, match="stale_extension"):
        service.decide(lambda: leader, directory, first)
    service.decide(lambda: leader, directory, second)


def test_additional_days_cannot_create_an_unrepresentable_duration(projects):
    reviews, sessions, owner, leader, target, peer, project, task = prepared(projects)
    service = ExtensionService(sessions, reviews.now)
    with pytest.raises(ProjectError, match="extension_duration_limit"):
        service.request(
            lambda: target,
            directory,
            {
                "project_id": project["id"],
                "task_id": task["task_id"],
                "project_version": project["version"],
                "version": task["version"],
                "request_id": str(uuid4()),
                "days": 3660,
                "reason": "Extra work",
                "confirm": True,
            },
        )
    with sessions() as s:
        assert s.scalar(select(func.count()).select_from(ExtensionRequest)) == 0


@pytest.mark.parametrize("boundary", ["reassigned", "inactive"])
def test_owner_can_resolve_stranded_request_without_approving_stale_assignment(projects, boundary):
    f = fixture(projects)
    service, _, sessions, owner, leader, target, peer, project, task, value, receipt = f
    lookup = directory
    with sessions() as session:
        original = session.get(TaskSchedule, task["task_id"]).current
        project["version"] = session.get(Project, project["id"]).version
        task["version"] = session.get(WorkTask, task["task_id"]).version
    if boundary == "reassigned":
        changed = service.tasks.change(
            lambda: leader,
            directory,
            change(
                project,
                peer,
                action="ASSIGN",
                task_id=task["task_id"],
                version=task["version"],
                title=None,
                instructions=None,
                acceptance_criteria=None,
            ),
        )
        project["version"], task["version"] = changed["project_version"], changed["version"]
    else:

        def lookup(ids):
            return [{**r, "active": r["account_id"] != target.account_id} for r in directory(ids)]

    assessed = service.assess(
        lambda: owner,
        lookup,
        {
            "project_id": project["id"],
            "extension_id": receipt["extension_id"],
            "project_version": project["version"],
            "version": 1,
            "reason": "Assignment requires a revised plan",
            "affected_team": "Recorded project team",
            "confirm": True,
        },
    )
    with sessions() as session:
        assessment = session.scalar(
            select(ExtensionAssessment).where(
                ExtensionAssessment.extension_id == receipt["extension_id"]
            )
        )
        command = {
            "project_id": project["id"],
            "extension_id": receipt["extension_id"],
            "assessment_id": assessment.id,
            "project_version": project["version"],
            "version": assessed["version"],
            "request_id": str(uuid4()),
            "outcome": "APPROVE",
            "reason": "Explicit owner resolution",
            "self_confirm": False,
            "owner_preview_id": None,
            "confirm": True,
        }
    with pytest.raises(ProjectError, match="extension_assignment_changed|task_assignee_ineligible"):
        service.decide(lambda: leader, lookup, command)
    with pytest.raises(ProjectError, match="owner_deadline_decision_required"):
        service.decide(lambda: leader, lookup, {**command, "outcome": "REQUEST_REPLAN"})
    service.decide(lambda: owner, lookup, {**command, "outcome": "REQUEST_REPLAN"})
    with sessions() as session:
        assert session.get(ExtensionRequest, receipt["extension_id"]).status == "REPLAN_REQUESTED"
        assert session.get(TaskSchedule, task["task_id"]).current == original
        assert session.scalar(select(ExtensionDecision)).schedule_change_id is None
        project["version"] = session.get(Project, project["id"]).version
    if boundary == "reassigned":
        fresh = service.request(
            lambda: peer,
            directory,
            {
                **value,
                "project_version": project["version"],
                "version": task["version"],
                "request_id": str(uuid4()),
            },
        )
        assert fresh["extension_id"] != receipt["extension_id"]
