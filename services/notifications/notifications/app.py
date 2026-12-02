"""Stateless in-portal delivery of authorized, persistent domain facts.

No mailbox, scheduler, independent approval logic or user-controlled upstream URL.
"""

import os
from hmac import compare_digest
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Request
from taskspace_security.settings import SecuritySettings
from taskspace_security.tokens import TokenVerifier

LABELS = {
    "COORDINATION_REQUEST": "A coordination request needs your response",
    "COORDINATION_RESPONDED": "Your coordination response is recorded",
    "COORDINATION_RESPONSE": "A coordination response has arrived",
    "EXTENSION_PENDING": "An extension request is pending assessment and decision",
    "EXTENSION_DECISION": "An extension decision has been recorded",
}


def create_app(settings=None, verifier=None, transport=None):
    settings = settings or SecuritySettings.from_environment()
    verifier = verifier or TokenVerifier(
        settings.issuer, settings.jwks_url, settings.audience, settings.client_id
    )
    key = os.environ["NOTIFICATIONS_SERVICE_KEY"]
    work_key = os.environ["PROJECT_WORK_SERVICE_KEY"]
    origin = os.environ.get("PROJECT_WORK_URL", "http://project-work:8000")
    url = urlsplit(origin)
    if (
        len(key) < 43
        or len(work_key) < 43
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path not in {"", "/"}
        or not url.netloc
        or (
            url.scheme != "https"
            and not (
                os.environ.get("AUTH_ALLOW_LOCAL_HTTP") == "true"
                and origin == "http://project-work:8000"
            )
        )
    ):
        raise ValueError("Invalid notification boundary")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/internal/project-notifications/{project_id}")
    def inbox(project_id: str, request: Request, page: int = 0):
        credential = request.headers.get("x-service-key", "")
        token = request.headers.get("authorization", "")
        if (
            not credential.isascii()
            or not compare_digest(credential, key)
            or not token.startswith("Bearer ")
        ):
            raise HTTPException(401, "Authentication required")
        try:
            identity = verifier.verify(token[7:])
            if identity.issuer != settings.issuer:
                raise ValueError()
        except Exception:
            raise HTTPException(401, "Authentication required") from None
        try:
            project_id = str(UUID(project_id))
            if not 0 <= page <= 10000:
                raise ValueError()
        except ValueError:
            raise HTTPException(400, "Invalid request") from None
        try:
            with httpx.Client(timeout=20, transport=transport, follow_redirects=False) as client:
                response = client.get(
                    origin.rstrip("/") + "/internal/project-notification-events/" + project_id,
                    params={"page": page},
                    headers={"Authorization": token, "X-Service-Key": work_key},
                )
            if response.status_code in {401, 403, 404}:
                raise HTTPException(response.status_code, "Access denied")
            response.raise_for_status()
            value = response.json()
            events = value["events"]
            if (
                len(events) > 650
                or type(value["employee"]) is not bool
                or type(value["has_more"]) is not bool
            ):
                raise ValueError()
            return {
                "items": [
                    {
                        "id": e["id"] + ":" + e["kind"],
                        "message": LABELS[e["kind"]],
                        "kind": e["kind"],
                        "created_at": e["created_at"],
                        "destination": "coordination"
                        if e["kind"].startswith("COORDINATION_")
                        else "team-extensions"
                        if e.get("team") is True
                        else "extensions",
                    }
                    for e in sorted(events, key=lambda e: (e["created_at"], e["id"]), reverse=True)
                ],
                "has_more": value["has_more"],
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Notifications unavailable") from None

    @app.get("/health/live")
    def live():
        return {"status": "up"}

    @app.middleware("http")
    async def privacy(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    return app
