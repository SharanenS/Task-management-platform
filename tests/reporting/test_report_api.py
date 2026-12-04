from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from jobs.app import create_app
from taskspace_security.settings import SecuritySettings
from test_report_jobs import jobs as jobs


@pytest.fixture
def boundary(jobs, monkeypatch):
    _, sessions, source, _, actor = jobs
    monkeypatch.setenv("JOBS_SERVICE_KEY", "j" * 43)
    settings = SecuritySettings(actor.issuer, actor.issuer + "/keys", "p" * 43)

    def verify(token):
        if token != "valid":
            raise ValueError("Invalid token")
        return actor

    with TestClient(
        create_app(settings, sessions, SimpleNamespace(verify=verify), source)
    ) as client:
        yield client, source, sessions, actor


HEADERS = {"Authorization": "Bearer valid", "X-Service-Key": "j" * 43}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer valid"},
        {"X-Service-Key": "j" * 43},
        {"Authorization": "Bearer forged", "X-Service-Key": "j" * 43},
        {"Authorization": "Bearer valid", "X-Service-Key": "wrong"},
    ],
)
def test_job_service_independently_verifies_gateway_and_requester(boundary, headers):
    client, *_ = boundary
    result = client.get("/internal/reports", headers=headers)
    assert result.status_code == 401


def test_payload_cannot_impersonate_requester_or_enqueue_arbitrary_work(boundary):
    client, *_ = boundary
    body = {"request_id": str(uuid4()), "kind": "WORK", "project_id": None, "confirm": True}
    for extra in [{"subject": str(uuid4())}, {"role": "ADMIN"}, {"url": "https://example.invalid"}]:
        assert (
            client.post("/internal/reports", headers=HEADERS, json={**body, **extra}).status_code
            == 400
        )
    assert (
        client.post(
            "/internal/reports", headers=HEADERS, json={**body, "kind": "EXECUTE"}
        ).status_code
        == 400
    )
    result = client.post(
        "/internal/reports", headers={**HEADERS, "X-Actor-Role": "ADMIN"}, json=body
    )
    assert result.status_code == 200 and result.json()["state"] == "PENDING"
    assert result.headers["cache-control"] == "no-store"


def test_inactive_requester_loses_even_empty_job_list_access(boundary):
    client, source, *_ = boundary
    source.enabled = False
    assert client.get("/internal/reports", headers=HEADERS).status_code == 403


def test_job_list_never_returns_old_private_counts_or_project_after_permission_change(boundary):
    client, source, *_ = boundary
    result = client.post(
        "/internal/reports",
        headers=HEADERS,
        json={"request_id": str(uuid4()), "kind": "WORK", "project_id": None, "confirm": True},
    )
    assert result.status_code == 200
    source.guard = "b" * 64
    data = client.get("/internal/reports", headers=HEADERS).json()["items"][0]
    assert data["row_count"] is None and data["title"] is None and data["project_id"] is None
    assert (
        client.get("/internal/reports/" + data["id"] + "/download", headers=HEADERS).status_code
        == 403
    )
