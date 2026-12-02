"""HR-only employment types cannot traverse accounts, grants or provisioning."""

from dataclasses import asdict

import strawberry
from strawberry.types import Info

from .organization_schema import (
    EmployeeChoice,
    OrganizationChangeResult,
    OrganizationHistory,
    OrganizationUnit,
)


@strawberry.type
class HrEmployee:
    id: strawberry.ID
    display_name: str
    active: bool
    version: int
    department_id: strawberry.ID | None
    department_name: str | None
    job_title_id: strawberry.ID | None
    job_title_name: str | None
    manager_id: strawberry.ID | None
    manager_name: str | None


@strawberry.type
class HrWorkspace:
    employees: list[HrEmployee]
    departments: list[OrganizationUnit]
    job_titles: list[OrganizationUnit]
    manager_options: list[EmployeeChoice]
    history: list[OrganizationHistory]
    has_more: bool
    has_more_units: bool
    has_more_choices: bool
    has_more_history: bool


@strawberry.input
class HrEmploymentInput:
    request_id: strawberry.ID
    confirm: bool
    action: str
    entity_id: strawberry.ID | None = None
    kind: str | None = None
    name: str | None = None
    version: int | None = None
    active: bool | None = None
    department_id: strawberry.ID | None = None
    job_title_id: strawberry.ID | None = None
    manager_id: strawberry.ID | None = None


@strawberry.type
class HrQuery:
    @strawberry.field
    async def hr_workspace(
        self,
        info: Info,
        page: int = 0,
        search: str = "",
        choice_page: int = 0,
        choice_search: str = "",
        unit_page: int = 0,
    ) -> HrWorkspace:
        value = await info.context.hr(
            "list",
            {
                "page": page,
                "search": search,
                "choice_page": choice_page,
                "choice_search": choice_search,
                "unit_page": unit_page,
            },
        )
        return HrWorkspace(
            **{
                **value,
                "employees": [HrEmployee(**e) for e in value["employees"]],
                "departments": [OrganizationUnit(**u) for u in value["departments"]],
                "job_titles": [OrganizationUnit(**u) for u in value["job_titles"]],
                "manager_options": [EmployeeChoice(**e) for e in value["manager_options"]],
                "history": [OrganizationHistory(**h) for h in value["history"]],
            }
        )

    @strawberry.field
    async def hr_employee(self, info: Info, id: strawberry.ID) -> HrEmployee:
        return HrEmployee(**await info.context.hr("detail", {"id": str(id)}))


@strawberry.type
class HrMutation:
    @strawberry.mutation
    async def change_hr_employment(
        self, info: Info, input: HrEmploymentInput
    ) -> OrganizationChangeResult:
        return OrganizationChangeResult(**await info.context.hr("change", asdict(input)))
