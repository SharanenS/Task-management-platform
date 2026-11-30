"""Typed private extension queue and explicit assessment/decision operations."""

from dataclasses import asdict

import strawberry
from strawberry.types import Info

from .project_schema import ProjectRecord


@strawberry.type
class ExtensionReceipt:
    extension_id: strawberry.ID
    version: int


@strawberry.type
class ExtensionRecord:
    id: strawberry.ID
    task_id: strawberry.ID
    title: str
    assignee_name: str
    own: bool
    days: int
    reason: str
    status: str
    version: int
    created_at: str
    assessment_id: strawberry.ID | None
    assessment_state: str
    forecast_at: str | None
    impact: str | None
    follow_up: str
    escalation_id: strawberry.ID | None
    escalation_version: int | None
    decision_outcome: str | None
    decision_reason: str | None
    decision_actor: str | None
    self_approval: bool
    fallback_id: strawberry.ID | None
    decided_at: str | None


@strawberry.type
class ExtensionWorkspace:
    project: ProjectRecord
    is_leader: bool
    can_assess: bool
    is_owner: bool
    current_deadline: str
    has_more: bool
    requests: list[ExtensionRecord]


@strawberry.input
class RequestExtensionInput:
    project_id: strawberry.ID
    task_id: strawberry.ID
    project_version: int
    version: int
    request_id: strawberry.ID
    days: int
    reason: str
    confirm: bool


@strawberry.input
class AssessExtensionInput:
    project_id: strawberry.ID
    extension_id: strawberry.ID
    project_version: int
    version: int
    reason: str
    affected_team: str
    confirm: bool


@strawberry.input
class DecideExtensionInput:
    project_id: strawberry.ID
    extension_id: strawberry.ID
    assessment_id: strawberry.ID
    project_version: int
    version: int
    request_id: strawberry.ID
    outcome: str
    reason: str
    self_confirm: bool
    owner_preview_id: strawberry.ID | None
    confirm: bool


@strawberry.type
class ExtensionQuery:
    @strawberry.field
    async def project_extensions(
        self, info: Info, id: strawberry.ID, page: int = 0
    ) -> ExtensionWorkspace:
        value = await info.context.projects("extensions", {"id": str(id), "page": page})
        return ExtensionWorkspace(
            **{
                **value,
                "project": ProjectRecord(**value["project"]),
                "requests": [ExtensionRecord(**r) for r in value["requests"]],
            }
        )


@strawberry.type
class ExtensionMutation:
    @strawberry.mutation
    async def request_extension(self, info: Info, input: RequestExtensionInput) -> ExtensionReceipt:
        return ExtensionReceipt(**await info.context.projects("extension-request", asdict(input)))

    @strawberry.mutation
    async def assess_extension(self, info: Info, input: AssessExtensionInput) -> ExtensionReceipt:
        return ExtensionReceipt(**await info.context.projects("extension-assess", asdict(input)))

    @strawberry.mutation
    async def decide_extension(self, info: Info, input: DecideExtensionInput) -> ExtensionReceipt:
        return ExtensionReceipt(**await info.context.projects("extension-decide", asdict(input)))
