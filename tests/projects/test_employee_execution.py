import json
from datetime import UTC, datetime

import pytest
from project_work.models import TaskChange, TaskSchedule
from project_work.personal_work import PersonalWorkService
from project_work.projects import ProjectError
from sqlalchemy import select

from .test_domain import projects as projects
from .test_domain import setup as setup
from .test_membership_api import gql
from .test_membership_api import membership_api as membership_api
from .test_personal_api import seed
from .test_reviews import act, decision, prepared
from .test_tasks import directory


def test_personal_execution_return_resubmit_and_approval_preserve_schedule(projects):
    reviews, sessions, _, leader, employee, peer, project, task = prepared(projects)
    personal = PersonalWorkService(sessions, lambda: datetime(2026, 1, 6, 12, tzinfo=UTC))

    def detail():
        return personal.detail(lambda: employee, directory, project["id"], task["task_id"])

    with sessions() as session:
        original = session.get(TaskSchedule, task["task_id"]).original
    assert detail()["can_act"] is True
    act(reviews, employee, project, task)
    act(
        reviews,
        employee,
        project,
        task,
        "PROGRESS",
        progress=100,
        blocker="Private blocker",
    )
    assert detail()["task"]["status"] == "IN_PROGRESS"
    assert detail()["task"]["completed_at"] is None
    act(
        reviews,
        employee,
        project,
        task,
        "SUBMIT",
        progress=100,
        blocker="Private blocker",
    )
    value = detail()
    assert value["can_act"] is False
    assert value["submissions"][0]["pending"] is True
    assert "snapshot" not in value["submissions"][0]
    request = decision(reviews, employee, project, task, self_confirm=True)
    with pytest.raises(ProjectError):
        reviews.decide(lambda: employee, directory, request)
    returned = reviews.decide(
        lambda: leader,
        directory,
        decision(
            reviews,
            leader,
            project,
            task,
            "RETURN",
            feedback="Supply acceptance evidence",
        ),
    )
    project["version"], task["version"] = (
        returned["project_version"],
        returned["version"],
    )
    value = detail()
    assert value["can_act"] is True
    assert value["submissions"][0]["decision"]["feedback"] == "Supply acceptance evidence"
    act(reviews, employee, project, task, "PROGRESS", progress=100, blocker=None)
    act(reviews, employee, project, task, "SUBMIT", progress=100)
    reviews.decide(lambda: leader, directory, decision(reviews, leader, project, task))
    value = detail()
    assert value["task"]["status"] == "COMPLETED"
    assert value["task"]["blocker"] is None
    assert value["task"]["completed_at"] is not None
    assert value["can_act"] is False
    assert len(value["submissions"]) == 2
    assert value["submissions"][0]["decision"]["self_approval"] is False
    assert value["version"] > task["version"]
    with sessions() as session:
        assert session.get(TaskSchedule, task["task_id"]).original == original
    with pytest.raises(ProjectError):
        personal.detail(lambda: peer, directory, project["id"], task["task_id"])


def test_personal_updates_are_bounded_and_exclude_foreign_actor_notes(projects):
    reviews, sessions, _, _, employee, peer, project, task = prepared(projects)
    act(reviews, employee, project, task)
    for i in range(27):
        act(reviews, employee, project, task, "PROGRESS", progress=i)
    with sessions() as session, session.begin():
        first = session.scalar(
            select(TaskChange).where(
                TaskChange.task_id == task["task_id"], TaskChange.action == "START"
            )
        )
        first.actor_id, first.reason = peer.account_id, "FOREIGN PRIVATE NOTE"
    value = PersonalWorkService(sessions).detail(
        lambda: employee, directory, project["id"], task["task_id"]
    )
    assert len(value["work_history"]) == 25
    assert value["has_more_history"] is True
    assert value["has_more_submissions"] is False
    assert value["work_history"][0]["progress"] == 26
    assert "FOREIGN PRIVATE NOTE" not in json.dumps(value)


def test_typed_personal_execution_detail_has_versions_and_no_peer_history(
    membership_api,
):
    task = seed(membership_api)
    _, gateway, _, _, project, *_ = membership_api
    result = gql(
        gateway,
        "query($p:ID!,$t:ID!){personalTask(projectId:$p,taskId:$t){"
        "version canAct hasMoreHistory hasMoreSubmissions workHistory{id note} "
        "submissions{id summary decision{feedback}}}}",
        p=project["id"],
        t=task,
    )
    assert "errors" not in result
    value = result["data"]["personalTask"]
    assert value["version"] > 0
    assert value["canAct"] is False  # Unscheduled work cannot start.
    assert value["workHistory"] == [] and value["submissions"] == []


@pytest.mark.parametrize(
    "selection",
    [
        "workHistory{note}",
        "submissions{summary decision{feedback}}",
        "version",
        "canAct",
    ],
)
def test_peer_summaries_cannot_traverse_execution_metadata(membership_api, selection):
    _, gateway, _, _, project, *_ = membership_api
    result = gql(
        gateway,
        "query($id:ID!){personalWork(id:$id){colleagues{" + selection + "}}}",
        id=project["id"],
    )
    assert result.get("data") is None and result["errors"]


def test_personal_submission_cannot_expose_opaque_snapshot(membership_api):
    task = seed(membership_api)
    _, gateway, _, _, project, *_ = membership_api
    result = gql(
        gateway,
        "query($p:ID!,$t:ID!){personalTask(projectId:$p,taskId:$t){submissions{snapshot}}}",
        p=project["id"],
        t=task,
    )
    assert result.get("data") is None and result["errors"]
