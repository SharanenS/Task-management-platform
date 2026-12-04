"""Typed employment coordination and separately authorized ownership handover."""

from dataclasses import asdict

import strawberry
from strawberry.types import Info

from .organization_schema import OrganizationChangeResult


@strawberry.type
class EmploymentHistory:
    id: strawberry.ID
    action: str
    actor_name: str
    note: str
    created_at: str


@strawberry.type
class EmploymentCase:
    id: strawberry.ID
    employee_id: strawberry.ID
    employee_name: str
    employee_version: int
    kind: str
    state: str
    access_state: str
    version: int
    reason: str
    department_id: strawberry.ID | None
    job_title_id: strawberry.ID | None
    manager_id: strawberry.ID | None
    history: list[EmploymentHistory]
    has_more_history: bool


@strawberry.type
class EmploymentWorkspace:
    cases: list[EmploymentCase]
    has_more: bool


@strawberry.type
class EmploymentResponsibilities:
    owned_projects: int
    active_tasks: int
    active_appointments: int
    reporting_employees: int


@strawberry.type
class EmploymentChangeResult:
    entity_id: strawberry.ID
    state: str
    access_state: str
    version: int


@strawberry.input
class EmploymentCommand:
    request_id: strawberry.ID
    action: str
    reason: str
    confirm: bool
    case_id: strawberry.ID | None = None
    employee_id: strawberry.ID | None = None
    employee_version: int | None = None
    version: int | None = None
    kind: str | None = None
    department_id: strawberry.ID | None = None
    job_title_id: strawberry.ID | None = None
    manager_id: strawberry.ID | None = None


@strawberry.type
class OwnershipCandidate:
    account_id: strawberry.ID
    display_name: str
    active: bool
    role: str


@strawberry.type
class OwnershipCandidates:
    candidates: list[OwnershipCandidate]
    has_more: bool


@strawberry.type
class OwnershipChange:
    id: strawberry.ID
    previous_owner_name: str
    owner_name: str
    reason: str
    project_version: int


@strawberry.type
class OwnershipHistory:
    changes: list[OwnershipChange]
    has_more: bool


@strawberry.input
class OwnershipTransfer:
    request_id: strawberry.ID
    project_id: strawberry.ID
    account_id: strawberry.ID
    version: int
    reason: str
    confirm: bool


@strawberry.type
class LifecycleQuery:
    @strawberry.field
    async def employment_lifecycle(self, info: Info, page: int = 0) -> EmploymentWorkspace:
        data = await info.context.employment("workspace", {"page": page})
        return EmploymentWorkspace(
            cases=[
                EmploymentCase(**{**r, "history": [EmploymentHistory(**e) for e in r["history"]]})
                for r in data["cases"]
            ],
            has_more=data["has_more"],
        )

    @strawberry.field
    async def employment_responsibilities(
        self, info: Info, employee_id: strawberry.ID
    ) -> EmploymentResponsibilities:
        return EmploymentResponsibilities(
            **await info.context.employment("responsibilities", {"id": str(employee_id)})
        )

    @strawberry.field
    async def ownership_candidates(self, info: Info, page: int = 0) -> OwnershipCandidates:
        data = await info.context.employment("candidates", {"page": page})
        return OwnershipCandidates(
            candidates=[OwnershipCandidate(**r) for r in data["candidates"]],
            has_more=data["has_more"],
        )

    @strawberry.field
    async def ownership_history(self, info: Info, project_id: strawberry.ID) -> OwnershipHistory:
        data = await info.context.employment("history", {"id": str(project_id)})
        return OwnershipHistory(
            changes=[OwnershipChange(**r) for r in data["changes"]], has_more=data["has_more"]
        )


@strawberry.type
class LifecycleMutation:
    @strawberry.mutation
    async def change_employment_lifecycle(
        self, info: Info, input: EmploymentCommand
    ) -> EmploymentChangeResult:
        return EmploymentChangeResult(**await info.context.employment("change", asdict(input)))

    @strawberry.mutation
    async def transfer_project_ownership(
        self, info: Info, input: OwnershipTransfer
    ) -> OrganizationChangeResult:
        return OrganizationChangeResult(**await info.context.employment("transfer", asdict(input)))
