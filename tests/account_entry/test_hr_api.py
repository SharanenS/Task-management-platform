from uuid import uuid4

import pytest
from people.models import Account
from sqlalchemy import select
from test_api import SETTINGS
from test_api import boundary as boundary

HEADERS = {"Authorization": "Bearer valid-provider-token", "X-Actor-Role": "ADMIN"}
PRIVATE = {"Authorization": "Bearer valid-provider-token", "X-Service-Key": SETTINGS.service_key}
QUERY = (
    "{hrWorkspace{employees{id displayName departmentName managerName} departments{id} hasMore}}"
)
MUTATION = "mutation($input:HrEmploymentInput!){changeHrEmployment(input:$input){entityId state}}"


def set_role(sessions, identity, role):
    with sessions() as s:
        a = s.scalar(select(Account).where(Account.subject == identity.subject))
        a.grants[0].role = role
        s.commit()


@pytest.mark.parametrize("role", ["HR", "ADMIN", "MANAGER", "EMPLOYEE"])
def test_hr_gateway_and_private_people_enforce_current_role(boundary, role):
    people, gateway, sessions, identity = boundary
    set_role(sessions, identity, role)
    read = gateway.post("/graphql", headers=HEADERS, json={"query": QUERY}).json()
    write = gateway.post(
        "/graphql",
        headers=HEADERS,
        json={
            "query": MUTATION,
            "variables": {
                "input": {
                    "requestId": str(uuid4()),
                    "action": "EMPLOYEE_CREATE",
                    "name": "HR directory person",
                    "confirm": True,
                }
            },
        },
    ).json()
    if role == "HR":
        assert "errors" not in read and "errors" not in write
        employee_id = write["data"]["changeHrEmployment"]["entityId"]
        direct = people.get("/internal/hr/employment/" + employee_id, headers=PRIVATE)
        assert direct.status_code == 200 and "account_id" not in direct.json()
    else:
        for value in (read, write):
            assert value["errors"][0]["extensions"]["code"] == "FORBIDDEN"
    assert people.get("/internal/hr/employment", headers=PRIVATE).status_code == (
        200 if role == "HR" else 403
    )


@pytest.mark.parametrize("field", ["accountId", "companyRole", "email", "subject", "password"])
def test_hr_profile_type_has_no_private_traversal(boundary, field):
    _, gateway, sessions, identity = boundary
    set_role(sessions, identity, "HR")
    response = gateway.post(
        "/graphql", headers=HEADERS, json={"query": "{hrWorkspace{employees{" + field + "}}}"}
    ).json()
    assert response.get("data") is None and response["errors"]


@pytest.mark.parametrize("field", ["accountId", "role", "email", "activeProfile"])
def test_hr_input_cannot_smuggle_account_authority(boundary, field):
    _, gateway, sessions, identity = boundary
    set_role(sessions, identity, "HR")
    response = gateway.post(
        "/graphql",
        headers=HEADERS,
        json={
            "query": MUTATION,
            "variables": {
                "input": {
                    "requestId": str(uuid4()),
                    "action": "EMPLOYEE_CREATE",
                    "name": "Person",
                    "confirm": True,
                    field: "forged",
                }
            },
        },
    ).json()
    assert response.get("data") is None and response["errors"]


def test_hr_cannot_use_admin_projects_or_calendar_and_revocation_is_immediate(boundary):
    people, gateway, sessions, identity = boundary
    set_role(sessions, identity, "HR")
    for query in [
        "{adminWorkspace{viewer{accountId}}}",
        "{accountAdministration{accounts{id}}}",
        "{organizationWorkspace{availableAccounts{id}}}",
        "{projectWorkspace{projects{id}}}",
        "{companyCalendar{current{id}}}",
    ]:
        value = gateway.post("/graphql", headers=HEADERS, json={"query": query}).json()
        assert value["errors"][0]["extensions"]["code"] == "FORBIDDEN"
    assert people.get("/internal/admin/organization", headers=PRIVATE).status_code == 403
    set_role(sessions, identity, "EMPLOYEE")
    response = gateway.post("/graphql", headers=HEADERS, json={"query": QUERY}).json()
    assert response["errors"][0]["extensions"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer valid-provider-token"},
        {"X-Service-Key": SETTINGS.service_key},
        {**PRIVATE, "Authorization": "Bearer forged"},
    ],
)
def test_private_hr_boundary_requires_both_verified_identity_and_service_key(boundary, headers):
    people, _, _, _ = boundary
    assert people.get("/internal/hr/employment", headers=headers).status_code == 401
    assert people.post("/internal/hr/employment", headers=headers, json={}).status_code == 401
