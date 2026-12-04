from uuid import uuid4

import pytest
from people.models import Account, EmployeeProfile
from sqlalchemy import select
from test_api import SETTINGS
from test_api import boundary as boundary
from test_hr_api import HEADERS, PRIVATE, set_role

QUERY = (
    "{employmentLifecycle(page:0){cases{id employeeId employeeName state accessState "
    "history{action note actorName}} hasMore}}"
)
MUTATION = (
    "mutation($input:EmploymentCommand!){changeEmploymentLifecycle(input:$input)"
    "{entityId state accessState version}}"
)


@pytest.mark.parametrize("role", ["HR", "ADMIN", "MANAGER", "EMPLOYEE"])
def test_both_boundaries_enforce_current_lifecycle_authority(boundary, role):
    people, gateway, sessions, identity = boundary
    set_role(sessions, identity, role)
    with sessions() as s:
        person = s.scalar(select(Account).where(Account.subject == identity.subject)).profile
        employee_id = person.id
    response = gateway.post("/graphql", headers=HEADERS, json={"query": QUERY}).json()
    command = dict(
        requestId=str(uuid4()),
        action="OPEN",
        kind="ONBOARDING",
        employeeId=employee_id,
        employeeVersion=1,
        reason="Confirmed onboarding",
        confirm=True,
    )
    written = gateway.post(
        "/graphql", headers=HEADERS, json={"query": MUTATION, "variables": {"input": command}}
    ).json()
    private = people.get("/internal/employment-lifecycle", headers=PRIVATE)
    if role in {"HR", "ADMIN"}:
        assert "errors" not in response and "errors" not in written and private.status_code == 200
        assert written["data"]["changeEmploymentLifecycle"]["state"] == "OPEN"
    else:
        assert response["errors"][0]["extensions"]["code"] == "FORBIDDEN"
        assert written["errors"][0]["extensions"]["code"] == "FORBIDDEN"
        assert private.status_code == 403


@pytest.mark.parametrize("field", ["accountId", "email", "subject", "companyRoles"])
def test_lifecycle_projection_has_no_account_or_sensitive_fields(boundary, field):
    _, gateway, _, _ = boundary
    response = gateway.post(
        "/graphql", headers=HEADERS, json={"query": "{employmentLifecycle{cases{" + field + "}}}"}
    ).json()
    assert response.get("data") is None and response["errors"]


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer valid-provider-token"},
        {"X-Service-Key": SETTINGS.service_key},
        {"Authorization": "Bearer forged", "X-Service-Key": SETTINGS.service_key},
    ],
)
def test_private_employment_endpoints_require_both_credentials(boundary, headers):
    people, *_ = boundary
    assert people.get("/internal/employment-lifecycle", headers=headers).status_code == 401
    assert (
        people.get("/internal/employment-reference/" + str(uuid4()), headers=headers).status_code
        == 401
    )


def test_lifecycle_employee_lookup_is_issuer_scoped(boundary):
    people, gateway, sessions, identity = boundary
    set_role(sessions, identity, "HR")
    with sessions() as s:
        person = EmployeeProfile(
            issuer="https://foreign.invalid", display_name="Foreign", active=True, version=1
        )
        s.add(person)
        s.commit()
        id = person.id
    response = gateway.post(
        "/graphql",
        headers=HEADERS,
        json={
            "query": MUTATION,
            "variables": {
                "input": dict(
                    requestId=str(uuid4()),
                    action="OPEN",
                    kind="ONBOARDING",
                    employeeId=id,
                    employeeVersion=1,
                    reason="Cannot cross issuer",
                    confirm=True,
                )
            },
        },
    ).json()
    assert response["errors"][0]["extensions"]["code"] == "LIFECYCLE_REJECTED"
    assert people.get("/internal/employment-reference/" + id, headers=PRIVATE).status_code == 404
