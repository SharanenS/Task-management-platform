"""Private responsibility counts over a fixed configured service boundary."""

import json
import os
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .management import ManagementError


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


def responsibility_snapshot(authorization, employee_id):
    origin = os.environ.get("PROJECT_WORK_URL", "http://project-work:8000")
    parsed = urlsplit(origin)
    if (
        parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
        or not parsed.netloc
        or (
            parsed.scheme != "https"
            and not (
                os.environ.get("AUTH_ALLOW_LOCAL_HTTP") == "true"
                and origin == "http://project-work:8000"
            )
        )
    ):
        raise ManagementError("responsibility_service_unavailable", 503)
    key = os.environ.get("PROJECT_WORK_SERVICE_KEY", "")
    if len(key) < 43:
        raise ManagementError("responsibility_service_unavailable", 503)
    request = Request(
        origin.rstrip("/") + "/internal/employment-responsibilities/" + employee_id,
        headers={"Authorization": authorization, "X-Service-Key": key},
        method="GET",
    )
    with build_opener(NoRedirect()).open(request, timeout=5) as response:
        data = response.read(4097)
    if len(data) > 4096:
        raise ManagementError("responsibility_service_unavailable", 503)
    return json.loads(data)
