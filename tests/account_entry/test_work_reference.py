import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from people import work_reference
from people.management import ManagementError


@pytest.mark.parametrize(
    "origin",
    [
        "http://foreign.invalid",
        "https://user:private@example.invalid",
        "https://example.invalid/path",
        "https://example.invalid?query=private",
    ],
)
def test_work_reference_rejects_unapproved_boundaries(monkeypatch, origin):
    monkeypatch.setenv("PROJECT_WORK_URL", origin)
    monkeypatch.setenv("AUTH_ALLOW_LOCAL_HTTP", "true")
    monkeypatch.setenv("PROJECT_WORK_SERVICE_KEY", "w" * 43)
    with pytest.raises(ManagementError):
        work_reference.responsibility_snapshot("Bearer private", str(uuid4()))


def test_work_reference_disallows_redirects_and_keeps_deadline_and_bounded_payload(monkeypatch):
    monkeypatch.setenv("PROJECT_WORK_URL", "http://project-work:8000")
    monkeypatch.setenv("AUTH_ALLOW_LOCAL_HTTP", "true")
    monkeypatch.setenv("PROJECT_WORK_SERVICE_KEY", "w" * 43)
    counts = dict(owned_projects=0, active_tasks=0, active_appointments=0, reporting_employees=0)

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self, limit):
            assert limit == 4097
            return json.dumps(counts).encode()

    def opener(handler):
        assert (
            handler.redirect_request(None, None, 302, "", {}, "https://untrusted.invalid") is None
        )

        def open(request, timeout):
            assert timeout == 5 and request.full_url.startswith(
                "http://project-work:8000/internal/employment-responsibilities/"
            )
            assert (
                request.get_header("Authorization") == "Bearer private"
                and request.get_header("X-service-key") == "w" * 43
            )
            return Response()

        return SimpleNamespace(open=open)

    monkeypatch.setattr(work_reference, "build_opener", opener)
    assert work_reference.responsibility_snapshot("Bearer private", str(uuid4())) == counts
