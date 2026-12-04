"""Fixed source boundaries and exact requester delegation; no stored user token."""

import os
from urllib.parse import urlsplit

import httpx

from .domain import ReportError


class ReportSource:
    def __init__(self, issuer, transport=None):
        self.issuer, self.transport = issuer, transport
        self.key = os.environ["REPORT_SOURCE_KEY"]
        if len(self.key) < 43:
            raise ValueError("Invalid report credential")
        self.people = self.origin("PEOPLE_URL", "http://people:8000")
        self.work = self.origin("PROJECT_WORK_URL", "http://project-work:8000")

    @staticmethod
    def origin(name, local):
        origin = os.environ.get(name, local)
        p = urlsplit(origin)
        if (
            p.username
            or p.password
            or p.query
            or p.fragment
            or p.path not in {"", "/"}
            or not p.netloc
            or (
                p.scheme != "https"
                and not (os.environ.get("AUTH_ALLOW_LOCAL_HTTP") == "true" and origin == local)
            )
        ):
            raise ValueError("Invalid report source boundary")
        return origin.rstrip("/")

    def call(self, origin, path, value):
        with httpx.Client(timeout=5, transport=self.transport, follow_redirects=False) as client:
            with client.stream(
                "POST", origin + path, headers={"X-Report-Source-Key": self.key}, json=value
            ) as response:
                if response.status_code in {401, 403, 404}:
                    raise ReportError("report_access_denied", 403)
                if response.status_code == 413:
                    raise ReportError("report_too_large", 413)
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 4 * 1024 * 1024:
                        raise ReportError("report_too_large", 413)
        import json

        return json.loads(body)

    def requester(self, identity):
        if identity.issuer != self.issuer:
            raise ReportError("report_access_denied", 403)
        return {"issuer": identity.issuer, "subject": identity.subject}

    def actor(self, identity):
        return self.call(self.people, "/internal/reports/actor", self.requester(identity))

    def __call__(self, identity, kind, project_id):
        requester = self.requester(identity)
        if kind == "EMPLOYMENT" and project_id is None:
            result = self.call(self.people, "/internal/reports/employment", requester)
        elif kind == "WORK":
            result = self.call(
                self.work,
                "/internal/reports/work",
                {"requester": requester, "project_id": project_id},
            )
        else:
            raise ReportError("invalid_report", 400)
        if not isinstance(result.get("guard"), str) or len(result["guard"]) != 64:
            raise ReportError("invalid_report_data", 503)
        return result
