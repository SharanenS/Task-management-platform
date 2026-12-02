from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from notifications.app import create_app
from taskspace_security.settings import SecuritySettings


@pytest.fixture
def notification_app(monkeypatch):
    monkeypatch.setenv("AUTH_ALLOW_LOCAL_HTTP", "true")
    monkeypatch.setenv("NOTIFICATIONS_SERVICE_KEY", "n" * 43)
    monkeypatch.setenv("PROJECT_WORK_SERVICE_KEY", "w" * 43)
    settings = SecuritySettings("https://fixture.invalid", "https://fixture.invalid/keys", "p" * 43)
    verifier = SimpleNamespace(
        verify=lambda token: (
            SimpleNamespace(issuer=settings.issuer)
            if token == "valid"
            else (_ for _ in ()).throw(ValueError())
        )
    )
    calls = []

    def work(request):
        calls.append(request)
        assert request.headers["x-service-key"] == "w" * 43
        return httpx.Response(
            200,
            json={
                "employee": True,
                "has_more": False,
                "events": [
                    {
                        "id": "event",
                        "kind": "EXTENSION_DECISION",
                        "created_at": "2026-12-02T00:00:00Z",
                    }
                ],
            },
        )

    with TestClient(create_app(settings, verifier, httpx.MockTransport(work))) as client:
        yield client, calls


def test_notifications_deliver_stable_minimal_authorized_facts(notification_app):
    client, calls = notification_app
    path = "/internal/project-notifications/" + str(uuid4())
    headers = {"Authorization": "Bearer valid", "X-Service-Key": "n" * 43}
    result = client.get(path, headers=headers)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == client.get(path, headers=headers).json()
    assert result.json()["items"][0]["destination"] == "extensions"
    assert set(result.json()["items"][0]) == {"id", "message", "kind", "created_at", "destination"}
    assert calls[0].headers["authorization"] == "Bearer valid"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid", "X-Service-Key": "n" * 43},
        {"Authorization": "Bearer valid", "X-Service-Key": "wrong"},
    ],
)
def test_rejected_identity_never_queries_domain(notification_app, headers):
    client, calls = notification_app
    assert (
        client.get("/internal/project-notifications/" + str(uuid4()), headers=headers).status_code
        == 401
    )
    assert calls == []


def test_domain_failure_is_closed(notification_app, monkeypatch):
    from notifications.app import httpx as module

    original = module.Client.get

    def reject(self, url, *args, **kwargs):
        if str(url).startswith("http://project-work:8000/"):
            return httpx.Response(403)
        return original(self, url, *args, **kwargs)

    monkeypatch.setattr(module.Client, "get", reject)
    client, _ = notification_app
    result = client.get(
        "/internal/project-notifications/" + str(uuid4()),
        headers={"Authorization": "Bearer valid", "X-Service-Key": "n" * 43},
    )
    assert result.status_code == 403
    assert "items" not in result.json()
