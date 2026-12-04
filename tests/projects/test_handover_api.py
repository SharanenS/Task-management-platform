from uuid import uuid4

from working_calendar.test_api import boundary as boundary
from working_calendar.test_api import headers

from projects.test_api import seed_calendar


def project(client):
    seed_calendar(client)
    preview = client.post(
        "/internal/projects/preview",
        headers=headers(),
        json={
            "name": "Owned handover project",
            "objectives": "Preserve commitments",
            "deadline_date": "2030-01-07",
        },
    ).json()
    result = client.post(
        "/internal/projects/create",
        headers=headers(),
        json={"request_id": str(uuid4()), "preview_id": preview["preview_id"], "confirm": True},
    )
    assert result.status_code == 200
    return result.json()


def test_hr_sees_counts_but_never_projects_or_handover_details(boundary):
    client, role, account_id, *_ = boundary
    p = project(client)
    employee_id = str(uuid4())
    role["extra_responses"] = {
        "/internal/employment-reference/" + employee_id: {
            "account_id": account_id,
            "reporting_employees": 2,
        }
    }
    role["value"] = "HR"
    response = client.get("/internal/employment-responsibilities/" + employee_id, headers=headers())
    assert response.status_code == 200 and response.json() == dict(
        owned_projects=1, active_tasks=0, active_appointments=0, reporting_employees=2
    )
    assert client.get("/internal/projects", headers=headers()).status_code == 403
    assert client.get("/internal/project-handover/" + p["id"], headers=headers()).status_code == 403
    assert client.get("/internal/project-handover-candidates", headers=headers()).status_code == 403


def test_private_transfer_checks_provider_and_current_owner_authority(boundary):
    client, role, account_id, *_ = boundary
    p = project(client)
    target = str(uuid4())
    role["extra_responses"] = {
        "/internal/project-owner-candidates": {
            "account_id": target,
            "display_name": "Next manager",
            "role": "MANAGER",
            "active": True,
        }
    }
    value = dict(
        project_id=p["id"],
        request_id=str(uuid4()),
        version=p["version"],
        account_id=target,
        reason="Confirmed handover",
        confirm=True,
    )
    for h in [{}, {"Authorization": "Bearer valid"}, {"X-Service-Key": "w" * 43}]:
        assert client.post("/internal/project-handover", headers=h, json=value).status_code == 401
    role["value"] = "MANAGER"
    result = client.post("/internal/project-handover", headers=headers(), json=value)
    assert result.status_code == 200
    assert client.get("/internal/projects/" + p["id"], headers=headers()).status_code == 404
    role["account_id"] = target
    assert client.get("/internal/projects/" + p["id"], headers=headers()).status_code == 200
    assert (
        client.get("/internal/project-handover/" + p["id"], headers=headers()).json()["changes"][0][
            "owner_name"
        ]
        == "Next manager"
    )
