from uuid import uuid4

import pytest

from .test_membership_api import gql
from .test_membership_api import membership_api as membership_api
from .test_task_api import MUTATION, prepared

QUERY = (
    "query($id:ID!){personalWork(id:$id){isLeader hasMore hasMoreColleagues "
    "tasks{id title instructions assignedAt readiness progress} "
    "colleagues{id title assigneeName status}}}"
)
DETAIL = (
    "query($project:ID!,$task:ID!){personalTask(projectId:$project,taskId:$task){"
    "task{id instructions prerequisites{id title status}}}}"
)


def seed(fixture):
    work, gateway, actor, targets, project, leader, peer = fixture
    value = prepared(fixture)
    result = gql(gateway, MUTATION, input=value)
    assert "errors" not in result
    return result["data"]["changeTask"]["taskId"]


def test_typed_personal_and_colleague_views_cannot_traverse_private_peer_fields(membership_api):
    task = seed(membership_api)
    work, gateway, actor, targets, project, leader, peer = membership_api
    own = gql(gateway, QUERY, id=project["id"])
    assert "errors" not in own
    assert own["data"]["personalWork"]["tasks"][0]["instructions"] == "Private description"
    actor["id"] = peer
    view = gql(gateway, QUERY, id=project["id"])["data"]["personalWork"]
    assert view["tasks"] == []
    assert view["colleagues"] == [
        {"id": task, "title": "Task title", "assigneeName": "Employee", "status": "PENDING"}
    ]
    denied = gql(gateway, DETAIL, project=project["id"], task=task)
    assert denied["errors"][0]["extensions"]["reason"] == "personal_task_not_found"
    for selection in [
        "instructions",
        "dueAt",
        "progress",
        "blocker",
        "duration",
        "history{reason}",
    ]:
        result = gql(
            gateway,
            "query($id:ID!){personalWork(id:$id){colleagues{" + selection + "}}}",
            id=project["id"],
        )
        assert "errors" in result and not result.get("data")
    result = gql(
        gateway, 'query($id:ID!){personalWork(id:$id,sort:"dueAt"){hasMore}}', id=project["id"]
    )
    assert "errors" in result and not result.get("data")


@pytest.mark.parametrize(
    "credential", [{}, {"X-Service-Key": "w" * 43}, {"Authorization": "Bearer valid"}]
)
def test_personal_internal_api_requires_service_and_identity(membership_api, credential):
    work, _, _, _, project, *_ = membership_api
    assert (
        work.get("/internal/personal-work/" + project["id"], headers=credential).status_code == 401
    )


def test_role_deactivation_unrelated_project_and_invalid_id_reject(membership_api):
    seed(membership_api)
    work, gateway, actor, targets, project, leader, peer = membership_api
    for role in ["ADMIN", "MANAGER", "HR"]:
        actor["role"] = role
        response = gql(gateway, QUERY, id=project["id"])
        assert "errors" in response
    actor["role"] = "EMPLOYEE"
    for project_id in [str(uuid4()), "invalid"]:
        assert "errors" in gql(gateway, QUERY, id=project_id)
    actor["active"] = False
    assert (
        gateway.post(
            "/graphql",
            headers={"Authorization": "Bearer valid"},
            json={"query": QUERY, "variables": {"id": project["id"]}},
        ).status_code
        == 403
    )


def test_nested_prerequisite_type_and_private_filters_are_rejected_before_execution(membership_api):
    _, gateway, _, _, project, *_ = membership_api
    for query in [
        "query($id:ID!){personalWork(id:$id){tasks{prerequisites{dueAt blocker}}}}",
        "query($id:ID!){personalWork(id:$id,progress:42){hasMoreColleagues}}",
        "query($id:ID!){personalWork(id:$id){colleagues{... on PersonalTask{instructions}}}}",
    ]:
        result = gql(gateway, query, id=project["id"])
        assert "errors" in result and not result.get("data")


def test_employee_project_empty_state_is_authorized_but_project_access_is_not(membership_api):
    _, gateway, actor, _, project, leader, peer = membership_api
    actor.update(role="EMPLOYEE", id=peer)
    result = gql(gateway, "{employeeProjects{projects{id} hasMore}}")
    assert result == {"data": {"employeeProjects": {"projects": [], "hasMore": False}}}
    denied = gql(gateway, QUERY, id=project["id"])
    assert denied["errors"][0]["extensions"]["reason"] == "project_not_found"
    actor["active"] = False
    assert (
        gateway.post(
            "/graphql",
            headers={"Authorization": "Bearer valid"},
            json={"query": "{employeeProjects{hasMore}}"},
        ).status_code
        == 403
    )


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "HR"])
def test_employee_projects_is_role_checked_independently_at_gateway(membership_api, role):
    _, gateway, actor, *_ = membership_api
    actor["role"] = role
    result = gql(gateway, "{employeeProjects{projects{id} hasMore}}")
    assert result["errors"][0]["extensions"]["code"] == "FORBIDDEN"
