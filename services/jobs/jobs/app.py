"""Private jobs API authenticates both gateway and requester independently."""

import os
from hmac import compare_digest

from fastapi import FastAPI, HTTPException, Request
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from taskspace_security.settings import SecuritySettings
from taskspace_security.tokens import TokenVerifier

from .domain import ReportError, ReportJobs
from .source import ReportSource


def create_app(settings=None, sessions=None, verifier=None, source=None):
    settings = settings or SecuritySettings.from_environment()
    key = os.environ["JOBS_SERVICE_KEY"]
    if len(key) < 43:
        raise ValueError("Invalid jobs credential")
    if sessions is None:
        sessions = sessionmaker(
            create_engine(os.environ["JOBS_DATABASE_URL"], pool_pre_ping=True, hide_parameters=True)
        )
    verifier = verifier or TokenVerifier(
        settings.issuer, settings.jwks_url, settings.audience, settings.client_id
    )
    reports = ReportJobs(sessions, source or ReportSource(settings.issuer))
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def identity(request):
        supplied = request.headers.get("x-service-key", "")
        bearer = request.headers.get("authorization", "")
        if (
            not supplied.isascii()
            or not compare_digest(key, supplied)
            or not bearer.startswith("Bearer ")
        ):
            raise HTTPException(401, "Authentication required")
        try:
            actor = verifier.verify(bearer[7:])
            if actor.issuer != settings.issuer:
                raise ValueError()
            return actor
        except Exception:
            raise HTTPException(401, "Authentication required") from None

    def call(request, action, value):
        current = identity(request)
        try:
            if action == "preview":
                if set(value) != {"kind", "project_id"}:
                    raise ReportError("invalid_report", 400)
                result = reports.preview(current, value["kind"], value["project_id"])
                return {
                    **{k: v for k, v in result.items() if k != "guard"},
                    "rows": result["rows"][:25],
                    "total_rows": len(result["rows"]),
                }
            if action == "request":
                return reports.request(current, value)
            if action == "list":
                return reports.list(current, value)
            if action == "status":
                return reports.status(current, value)
            return reports.download(current, value)
        except ReportError as error:
            raise HTTPException(error.status, error.code) from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Report service unavailable") from None

    @app.post("/internal/reports/preview")
    def preview(request: Request, value: dict):
        return call(request, "preview", value)

    @app.post("/internal/reports")
    def request_report(request: Request, value: dict):
        return call(request, "request", value)

    @app.get("/internal/reports")
    def list_reports(request: Request, page: int = 0):
        return call(request, "list", page)

    @app.get("/internal/reports/{job_id}")
    def report_status(request: Request, job_id: str):
        return call(request, "status", job_id)

    @app.get("/internal/reports/{job_id}/download")
    def download(request: Request, job_id: str):
        return call(request, "download", job_id)

    @app.get("/health/live")
    def live():
        return {"status": "up"}

    @app.get("/health/ready")
    def ready():
        try:
            with sessions() as s:
                s.execute(text("SELECT 1 FROM export_jobs LIMIT 1"))
            return {"status": "up"}
        except Exception:
            raise HTTPException(503, "Report store unavailable") from None

    @app.middleware("http")
    async def privacy(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    return app
