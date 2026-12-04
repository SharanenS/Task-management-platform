"""Private people API: authenticate the gateway and independently verify its bearer."""

import os
from dataclasses import asdict
from hmac import compare_digest

from fastapi import FastAPI, HTTPException, Request
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from taskspace_security.report_access import delegated_identity
from taskspace_security.settings import SecuritySettings
from taskspace_security.tokens import TokenVerifier

from .access import AccessDenied, resolve_actor
from .hr import HrEmployment
from .identity_admin import IdentityAdministration
from .lifecycle import EmploymentLifecycle
from .management import AccountManagement, ManagementError
from .organization import OrganizationManagement
from .project_directory import ProjectDirectory
from .reporting import EmploymentReporting
from .work_reference import responsibility_snapshot


def create_app(settings=None, sessions=None, verifier=None, provider=None, responsibilities=None):
    settings = settings or SecuritySettings.from_environment()
    if sessions is None:
        engine = create_engine(
            os.environ["PEOPLE_DATABASE_URL"], pool_pre_ping=True, hide_parameters=True
        )
        sessions = sessionmaker(engine)
    verifier = verifier or TokenVerifier(
        settings.issuer, settings.jwks_url, settings.audience, settings.client_id
    )
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    management = AccountManagement(sessions, provider or (lambda: IdentityAdministration(settings)))

    organization = OrganizationManagement(
        sessions, provider or (lambda: IdentityAdministration(settings))
    )

    @app.post("/internal/reports/actor")
    def report_actor(request: Request, value: dict):
        try:
            identity = delegated_identity(request.headers, value, settings.issuer)
            with sessions() as session:
                return asdict(resolve_actor(session, identity))
        except PermissionError:
            raise HTTPException(401, "Authentication required") from None
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except Exception:
            raise HTTPException(503, "Report authority unavailable") from None

    @app.post("/internal/reports/employment")
    def employment_report(request: Request, value: dict):
        try:
            identity = delegated_identity(request.headers, value, settings.issuer)
            return EmploymentReporting(sessions).snapshot(identity)
        except PermissionError:
            raise HTTPException(401, "Authentication required") from None
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except Exception:
            raise HTTPException(503, "Report unavailable") from None

    @app.get("/health/live")
    def live():
        return {"status": "up"}

    @app.get("/health/ready")
    def ready():
        try:
            with sessions() as session:
                session.execute(text("SELECT 1 FROM accounts LIMIT 1"))
            return {"status": "up"}
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    def current_identity(request: Request):
        service_key = request.headers.get("x-service-key", "")
        if not service_key.isascii() or not compare_digest(service_key, settings.service_key):
            raise HTTPException(401, "Authentication required")
        authorization = request.headers.get("authorization", "")
        if not authorization.startswith("Bearer "):
            raise HTTPException(401, "Authentication required")
        try:
            return verifier.verify(authorization[7:])
        except Exception:
            raise HTTPException(401, "Authentication required") from None

    def current_actor(request: Request):
        identity = current_identity(request)
        try:
            with sessions() as session:
                value = resolve_actor(session, identity)
                return value
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.get("/internal/actor")
    def actor(request: Request):
        return asdict(current_actor(request))

    @app.get("/internal/project-candidates")
    def project_candidates(
        request: Request, page: int = 0, search: str = "", account_id: str | None = None
    ):
        try:
            return ProjectDirectory(sessions).lookup(
                current_identity(request), account_id, page, search
            )
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except (ValueError, TypeError):
            raise HTTPException(400, "Invalid candidate request") from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Authority unavailable") from None

    @app.post("/internal/task-references")
    def task_references(request: Request, value: dict):
        try:
            if set(value) != {"account_ids"}:
                raise ValueError("Invalid account references")
            return ProjectDirectory(sessions).task_references(
                current_identity(request), value["account_ids"]
            )
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(400, "Invalid account references") from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Authority unavailable") from None

    @app.get("/internal/admin/workspace")
    def admin_workspace(request: Request):
        actor = current_actor(request)
        if actor.company_roles != ("ADMIN",) or "admin:workspace:read" not in actor.permissions:
            raise HTTPException(403, "Access denied")
        return asdict(actor)

    @app.get("/internal/admin/accounts")
    def accounts(request: Request, page: int = 0):
        try:
            return management.list(current_identity(request), page)
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.post("/internal/admin/accounts/{command}")
    def account_command(command: str, value: dict, request: Request):
        identity = current_identity(request)
        try:
            if command == "create":
                return management.create(identity, value)
            if command == "recover":
                return management.recover(identity, value)
            if command == "change":
                return management.change(identity, value)
            raise HTTPException(404, "Not found")
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.get("/internal/project-owner-candidates")
    def owner_candidates(request: Request, account_id: str | None = None, page: int = 0):
        try:
            return ProjectDirectory(sessions).owners(current_identity(request), account_id, page)
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except (ValueError, TypeError):
            raise HTTPException(400, "Invalid candidate request") from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Authority unavailable") from None

    def lifecycle(request):
        def outstanding(employee_id):
            if responsibilities is not None:
                return responsibilities(employee_id)
            return responsibility_snapshot(request.headers["authorization"], employee_id)

        return EmploymentLifecycle(sessions, outstanding)

    def lifecycle_call(request, command, value):
        try:
            identity = current_identity(request)
            service = lifecycle(request)
            if command == "workspace":
                return service.workspace(identity, value)
            if command == "reference":
                return service.reference(identity, value)
            return service.change(identity, value)
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Employment services unavailable") from None

    @app.get("/internal/employment-lifecycle")
    def employment_workspace(request: Request, page: int = 0):
        return lifecycle_call(request, "workspace", page)

    @app.post("/internal/employment-lifecycle")
    def employment_change(request: Request, value: dict):
        return lifecycle_call(request, "change", value)

    @app.get("/internal/employment-reference/{employee_id}")
    def employment_reference(employee_id: str, request: Request):
        return lifecycle_call(request, "reference", employee_id)

    @app.get("/internal/hr/employment")
    def hr_workspace(
        request: Request,
        page: int = 0,
        search: str = "",
        choice_page: int = 0,
        choice_search: str = "",
        unit_page: int = 0,
    ):
        try:
            return HrEmployment(sessions).workspace(
                current_identity(request), page, search, choice_page, choice_search, unit_page
            )
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.get("/internal/hr/employment/{employee_id}")
    def hr_employee(employee_id: str, request: Request):
        try:
            return HrEmployment(sessions).employee(current_identity(request), employee_id)
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.post("/internal/hr/employment")
    def hr_change(value: dict, request: Request):
        try:
            return HrEmployment(sessions).change(current_identity(request), value)
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.get("/internal/admin/organization")
    def organization_workspace(request: Request, page: int = 0, search: str = ""):
        identity = current_identity(request)
        try:
            return organization.workspace(identity, page, search)
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.post("/internal/admin/organization")
    def organization_change(value: dict, request: Request):
        identity = current_identity(request)
        try:
            return organization.change(identity, value)
        except AccessDenied:
            raise HTTPException(403, "Access denied") from None
        except ManagementError as error:
            raise HTTPException(error.status, error.code) from None
        except Exception:
            raise HTTPException(503, "Service unavailable") from None

    @app.middleware("http")
    async def private_responses(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    return app
