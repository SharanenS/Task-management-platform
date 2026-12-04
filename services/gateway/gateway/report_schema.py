"""Typed report projections and requester-owned queued CSV exports."""

import strawberry
from strawberry.types import Info


@strawberry.type
class ReportCount:
    label: str
    value: int


@strawberry.type
class ReportRow:
    key: str
    cells: list[str]


@strawberry.type
class ReportSnapshot:
    title: str
    scope: str
    generated_at: str
    note: str
    columns: list[str]
    rows: list[ReportRow]
    total_rows: int
    metrics: list[ReportCount]
    distribution: list[ReportCount]
    trend: list[ReportCount]


@strawberry.type
class ReportJob:
    id: strawberry.ID
    kind: str
    project_id: strawberry.ID | None
    state: str
    failure_code: str | None
    created_at: str
    completed_at: str | None
    expires_at: str
    row_count: int | None
    title: str | None


@strawberry.type
class ReportJobList:
    items: list[ReportJob]
    has_more: bool


@strawberry.type
class ReportDownload:
    csv: str
    filename: str


@strawberry.input
class RequestReport:
    request_id: strawberry.ID
    kind: str
    confirm: bool
    project_id: strawberry.ID | None = None


@strawberry.type
class ReportQuery:
    @strawberry.field
    async def role_report(
        self, info: Info, kind: str, project_id: strawberry.ID | None = None
    ) -> ReportSnapshot:
        data = await info.context.reporting(
            "preview", {"kind": kind, "project_id": str(project_id) if project_id else None}
        )
        return ReportSnapshot(
            **{
                k: v
                for k, v in data.items()
                if k != "guard" and k not in {"rows", "metrics", "distribution", "trend"}
            },
            rows=[ReportRow(**r) for r in data["rows"]],
            **{
                k: [ReportCount(**r) for r in data[k]] for k in ("metrics", "distribution", "trend")
            },
        )

    @strawberry.field
    async def report_jobs(self, info: Info, page: int = 0) -> ReportJobList:
        data = await info.context.reporting("list", {"page": page})
        return ReportJobList(
            items=[ReportJob(**r) for r in data["items"]], has_more=data["has_more"]
        )

    @strawberry.field
    async def report_job(self, info: Info, id: strawberry.ID) -> ReportJob:
        return ReportJob(**await info.context.reporting("status", {"id": str(id)}))

    @strawberry.field
    async def report_download(self, info: Info, id: strawberry.ID) -> ReportDownload:
        return ReportDownload(**await info.context.reporting("download", {"id": str(id)}))


@strawberry.type
class ReportMutation:
    @strawberry.mutation
    async def request_report(self, info: Info, input: RequestReport) -> ReportJob:
        from dataclasses import asdict

        return ReportJob(**await info.context.reporting("request", asdict(input)))
