from uuid import uuid4

import pytest
from working_calendar.test_api import headers

from .test_membership_api import gql
from .test_membership_api import membership_api as membership_api
from .test_schedule_api import COMMIT, PREVIEW
from .test_task_api import MUTATION, prepared

QUERY = (
    "query($id:ID!){projectExtensions(id:$id){project{id version} canAssess isLeader "
    "requests{id version reason assessmentState forecastAt impact}}}"
)
REQUEST = (
    "mutation($input:RequestExtensionInput!){requestExtension(input:$input){extensionId version}}"
)
ASSESS = (
    "mutation($input:AssessExtensionInput!){assessExtension(input:$input){extensionId version}}"
)
DECIDE = (
    "mutation($input:DecideExtensionInput!){decideExtension(input:$input){extensionId version}}"
)


def test_graphql_extension_pipeline_typed_authority_and_private_projection(
    membership_api,
):
    work, gateway, actor, targets, project, leader, peer = membership_api
    task = gql(gateway, MUTATION, input=prepared(membership_api))["data"]["changeTask"]
    preview = gql(
        gateway,
        PREVIEW,
        input=dict(
            projectId=project["id"],
            taskId=task["taskId"],
            projectVersion=task["projectVersion"],
            version=task["version"],
            requestedStart="2030-01-02",
            duration=3,
            prerequisites=[],
            reason="Owned schedule",
        ),
    )["data"]["previewTaskSchedule"]
    saved = gql(
        gateway,
        COMMIT,
        input=dict(
            projectId=project["id"],
            previewId=preview["previewId"],
            requestId=str(uuid4()),
            confirm=True,
        ),
    )["data"]["commitTaskSchedule"]
    tasks = gql(
        gateway,
        "query($id:ID!){projectTasks(id:$id){tasks{details{version}}}}",
        id=project["id"],
    )["data"]["projectTasks"]
    value = dict(
        projectId=project["id"],
        taskId=task["taskId"],
        projectVersion=saved["projectVersion"],
        version=tasks["tasks"][0]["details"]["version"],
        requestId=str(uuid4()),
        days=2,
        reason="Owned extra work",
        confirm=True,
    )
    receipt = gql(gateway, REQUEST, input=value)["data"]["requestExtension"]
    current = gql(gateway, QUERY, id=project["id"])["data"]["projectExtensions"]
    assert current["requests"][0]["assessmentState"] == "UNASSESSED"
    result = gql(
        gateway,
        ASSESS,
        input=dict(
            projectId=project["id"],
            extensionId=receipt["extensionId"],
            projectVersion=current["project"]["version"],
            version=receipt["version"],
            reason="Pending follow up",
            affectedTeam="Recorded team context",
            confirm=True,
        ),
    )
    assert "errors" not in result
    actor["id"] = peer
    assert gql(gateway, QUERY, id=project["id"])["data"]["projectExtensions"]["requests"] == []
    assert gql(gateway, REQUEST, input=value)["errors"][0]["extensions"]["code"] == "FORBIDDEN"
    actor["active"] = False
    assert (
        work.get("/internal/project-extensions/" + project["id"], headers=headers()).status_code
        == 403
    )


@pytest.mark.parametrize(
    "credential", [{}, {"X-Service-Key": "w" * 43}, {"Authorization": "Bearer valid"}]
)
def test_extension_private_api_requires_both_credentials(membership_api, credential):
    work, _, _, _, project, *_ = membership_api
    assert (
        work.get("/internal/project-extensions/" + project["id"], headers=credential).status_code
        == 401
    )
    for action in ["request", "assess", "decide"]:
        assert (
            work.post(
                "/internal/project-extensions/" + action, headers=credential, json={}
            ).status_code
            == 401
        )


def test_malformed_extension_project_is_not_an_outage(membership_api):
    _, gateway, *_ = membership_api
    result = gql(gateway, QUERY, id="not-a-project")
    assert result["errors"][0]["extensions"] == {
        "code": "PROJECT_REJECTED",
        "reason": "project_not_found",
    }
