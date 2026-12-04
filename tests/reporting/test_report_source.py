import json
from uuid import uuid4

import httpx
import pytest
from jobs.domain import ReportError
from jobs.source import ReportSource
from taskspace_security.report_access import delegated_identity
from taskspace_security.tokens import Identity


def configured(monkeypatch):
    monkeypatch.setenv("AUTH_ALLOW_LOCAL_HTTP", "true")
    monkeypatch.setenv("REPORT_SOURCE_KEY", "r" * 43)
    return Identity("https://identity.example/realms/taskspace-portals", str(uuid4()))


def test_delegation_requires_dedicated_key_exact_issuer_and_subject(monkeypatch):
    identity = configured(monkeypatch)
    value = {"issuer": identity.issuer, "subject": identity.subject}
    assert delegated_identity({"x-report-source-key": "r" * 43}, value, identity.issuer) == identity
    for headers, data in [
        ({}, value),
        ({"x-report-source-key": "p" * 43}, value),
        ({"x-report-source-key": "r" * 43}, {**value, "role": "ADMIN"}),
        ({"x-report-source-key": "r" * 43}, {**value, "issuer": "https://other.example"}),
        ({"x-report-source-key": "r" * 43}, {**value, "subject": "invalid"}),
    ]:
        with pytest.raises(PermissionError):
            delegated_identity(headers, data, identity.issuer)


def test_source_transmits_no_user_token_or_client_role(monkeypatch):
    identity = configured(monkeypatch)
    requests = []

    def source(request):
        requests.append(request)
        assert request.headers["x-report-source-key"] == "r" * 43
        assert "authorization" not in request.headers
        assert json.loads(request.content) == {
            "requester": {"issuer": identity.issuer, "subject": identity.subject},
            "project_id": None,
        }
        return httpx.Response(200, json={"guard": "a" * 64})

    assert (
        ReportSource(identity.issuer, httpx.MockTransport(source))(identity, "WORK", None)["guard"]
        == "a" * 64
    )
    assert len(requests) == 1


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000",
        "http://people:8001",
        "http://people:8000/path",
        "https://user:password@example.invalid",
        "https://example.invalid?x=1",
    ],
)
def test_source_rejects_wrong_origin_port_path_credentials_or_query(monkeypatch, url):
    identity = configured(monkeypatch)
    monkeypatch.setenv("PEOPLE_URL", url)
    with pytest.raises(ValueError):
        ReportSource(identity.issuer)


def test_source_refuses_redirect_and_permission_failure(monkeypatch):
    identity = configured(monkeypatch)
    for status in [302, 403]:
        calls = []

        def respond(request):
            calls.append(request)
            return httpx.Response(status, headers={"location": "https://outside.invalid"})

        source = ReportSource(identity.issuer, httpx.MockTransport(respond))
        with pytest.raises((httpx.HTTPStatusError, ReportError)):
            source(identity, "WORK", None)
        assert len(calls) == 1
