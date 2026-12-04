import json
from types import SimpleNamespace

import httpx
from fastapi.testclient import TestClient
from gateway.app import create_app as gateway_app
from project_work.app import create_app
from taskspace_security.settings import SecuritySettings
from taskspace_security.tokens import Identity

from .test_domain import projects as projects
from .test_domain import setup as setup
from .test_reviews import prepared


def test_private_report_route_resolves_current_actor_and_rejects_hr_or_spoofing(
    projects, monkeypatch
):
    _, sessions, owner, _, _, _, project, _ = prepared(projects)
    monkeypatch.setenv("REPORT_SOURCE_KEY", "r" * 43)
    monkeypatch.setenv("AUTH_ALLOW_LOCAL_HTTP", "true")
    settings = SecuritySettings(owner.issuer, "https://identity.example/keys", "p" * 43)
    role = ["MANAGER"]
    subject = "00000000-0000-4000-8000-000000000020"

    def actor(request):
        assert request.url.path == "/internal/reports/actor"
        assert request.headers["x-report-source-key"] == "r" * 43
        assert "authorization" not in request.headers
        assert json.loads(request.content) == {"issuer": owner.issuer, "subject": subject}
        return httpx.Response(
            200,
            json={
                "account_id": owner.account_id,
                "display_name": "Current actor",
                "company_roles": role,
            },
        )

    app = create_app(
        settings,
        sessions,
        SimpleNamespace(verify=lambda _: None),
        httpx.MockTransport(actor),
        "w" * 43,
    )
    headers = {"X-Report-Source-Key": "r" * 43, "X-Actor-Role": "ADMIN"}
    body = {"requester": {"issuer": owner.issuer, "subject": subject}, "project_id": project["id"]}
    with TestClient(app) as client:
        assert client.post("/internal/reports/work", json=body).status_code == 401
        report = client.post("/internal/reports/work", headers=headers, json=body)
        assert report.status_code == 200 and report.json()["metrics"][0]["value"] == 1
        role[:] = ["HR"]
        assert client.post("/internal/reports/work", headers=headers, json=body).status_code == 403
        assert (
            client.post(
                "/internal/reports/work", headers=headers, json={**body, "role": "ADMIN"}
            ).status_code
            == 400
        )


def test_gateway_forwards_verified_bearer_only_to_configured_jobs_boundary(monkeypatch):
    monkeypatch.setenv("AUTH_ALLOW_LOCAL_HTTP", "true")
    monkeypatch.setenv("JOBS_SERVICE_KEY", "j" * 43)
    identity = Identity(
        "https://identity.example/realms/taskspace-portals", "00000000-0000-4000-8000-000000000020"
    )
    settings = SecuritySettings(identity.issuer, "https://identity.example/keys", "p" * 43)
    calls = []

    def transport(request):
        assert request.headers["authorization"] == "Bearer verified"
        if request.url.host == "people":
            assert request.headers["x-service-key"] == settings.service_key
            return httpx.Response(
                200,
                json={
                    "account_id": identity.subject,
                    "employee_id": identity.subject,
                    "display_name": "Current employee",
                    "company_roles": ["EMPLOYEE"],
                    "permissions": ["account:self:read"],
                },
            )
        calls.append(request)
        assert request.url.host == "jobs" and request.url.port == 8000
        assert request.headers["x-service-key"] == "j" * 43
        assert "x-actor-role" not in request.headers
        return httpx.Response(403)

    def verify(token):
        assert token == "verified"
        return identity

    with TestClient(
        gateway_app(settings, SimpleNamespace(verify=verify), httpx.MockTransport(transport))
    ) as client:
        result = client.post(
            "/graphql",
            headers={"Authorization": "Bearer verified", "X-Actor-Role": "ADMIN"},
            json={"query": '{roleReport(kind:"WORK"){title}}'},
        ).json()
        assert result["errors"][0]["extensions"]["code"] == "FORBIDDEN"
        assert len(calls) == 1
        hidden = client.post(
            "/graphql",
            headers={"Authorization": "Bearer verified"},
            json={"query": '{roleReport(kind:"WORK"){guard}}'},
        ).json()
        assert hidden.get("data") is None and hidden["errors"]
        assert len(calls) == 1
