"""Separate employee-owned task and public colleague types prevent private field traversal."""

import strawberry
from strawberry.types import Info

from .project_schema import ProjectRecord
from .review_schema import CompletionDecision, WorkUpdate


@strawberry.type
class ColleagueTaskSummary:
    id: strawberry.ID
    title: str
    assignee_name: str | None
    status: str


@strawberry.type
class PersonalTask:
    id: strawberry.ID
    title: str
    assignee_name: str | None
    status: str
    instructions: str
    acceptance_criteria: str
    assigned_at: str
    requested_start: str | None
    duration: int | None
    starts_at: str | None
    due_at: str | None
    original_starts_at: str | None
    original_due_at: str | None
    readiness: str
    issue: str | None
    prerequisites: list[ColleagueTaskSummary]
    progress: int | None
    blocker: str | None
    started_at: str | None
    completed_at: str | None


def personal(value):
    return PersonalTask(
        **{
            **value,
            "prerequisites": [ColleagueTaskSummary(**r) for r in value["prerequisites"]],
        }
    )


@strawberry.type
class PersonalWorkWorkspace:
    project: ProjectRecord
    is_leader: bool
    has_more: bool
    has_more_colleagues: bool
    tasks: list[PersonalTask]
    colleagues: list[ColleagueTaskSummary]


@strawberry.type
class PersonalSubmission:
    id: strawberry.ID
    summary: str
    submitted_at: str
    pending: bool
    decision: CompletionDecision | None


@strawberry.type
class PersonalTaskDetail:
    project: ProjectRecord
    task: PersonalTask
    version: int
    can_act: bool
    work_history: list[WorkUpdate]
    submissions: list[PersonalSubmission]
    has_more_history: bool
    has_more_submissions: bool


@strawberry.type
class EmployeeProjectList:
    projects: list[ProjectRecord]
    has_more: bool


@strawberry.type
class PersonalWorkQuery:
    @strawberry.field
    async def employee_projects(
        self, info: Info, page: int = 0, search: str = ""
    ) -> EmployeeProjectList:
        value = await info.context.projects("personal-projects", {"page": page, "search": search})
        return EmployeeProjectList(
            projects=[ProjectRecord(**r) for r in value["projects"]],
            has_more=value["has_more"],
        )

    @strawberry.field
    async def personal_work(
        self, info: Info, id: strawberry.ID, page: int = 0, colleague_page: int = 0
    ) -> PersonalWorkWorkspace:
        value = await info.context.projects(
            "personal-work",
            {"id": str(id), "page": page, "colleague_page": colleague_page},
        )
        return PersonalWorkWorkspace(
            **{
                **value,
                "project": ProjectRecord(**value["project"]),
                "tasks": [personal(r) for r in value["tasks"]],
                "colleagues": [ColleagueTaskSummary(**r) for r in value["colleagues"]],
            }
        )

    @strawberry.field
    async def personal_task(
        self, info: Info, project_id: strawberry.ID, task_id: strawberry.ID
    ) -> PersonalTaskDetail:
        value = await info.context.projects(
            "personal-task", {"id": str(project_id), "task_id": str(task_id)}
        )
        return PersonalTaskDetail(
            **{
                **value,
                "project": ProjectRecord(**value["project"]),
                "task": personal(value["task"]),
                "work_history": [WorkUpdate(**r) for r in value["work_history"]],
                "submissions": [
                    PersonalSubmission(
                        **{
                            **r,
                            "decision": CompletionDecision(**r["decision"])
                            if r["decision"]
                            else None,
                        }
                    )
                    for r in value["submissions"]
                ],
            }
        )
