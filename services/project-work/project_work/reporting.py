"""Role-scoped reporting uses only current authorized rows before aggregation."""

import json
from collections import Counter
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from taskspace_security.report_access import permission_fingerprint

from .memberships import read_actor
from .models import Project, ProjectMember, TaskAssignment, TaskExecution, TaskSchedule, WorkTask
from .projects import ProjectError, utc
from .tasks import TaskService

STATES = ("PENDING", "IN_PROGRESS", "AWAITING_REVIEW", "COMPLETED", "CANCELLED")
MAX_ROWS = 5000


class WorkReporting:
    def __init__(self, sessions, now=None):
        self.sessions = sessions
        self.tasks = TaskService(sessions)
        self.now = now or (lambda: datetime.now(UTC))

    def snapshot(self, authority, project_id=None):
        actor = read_actor(authority)
        with self.sessions() as s:
            projects = select(Project).where(Project.issuer == actor.issuer)
            supervisor = actor.role in {"ADMIN", "MANAGER"}
            if project_id is not None:
                current, project, _, supervisor = self.tasks.scope(s, authority, project_id)
                if current != actor:
                    raise ProjectError("report_access_denied", 403)
                projects = projects.where(Project.id == project.id)
            elif actor.role == "MANAGER":
                projects = projects.where(Project.owner_id == actor.account_id)
            elif actor.role == "EMPLOYEE":
                projects = projects.where(
                    Project.id.in_(
                        select(ProjectMember.project_id).where(
                            ProjectMember.issuer == actor.issuer,
                            ProjectMember.account_id == actor.account_id,
                            ProjectMember.active.is_(True),
                        )
                    )
                )
            allowed = s.scalars(projects.order_by(Project.id).limit(1001)).all()
            if len(allowed) > 1000:
                raise ProjectError("report_too_large", 413)
            names = {p.id: p.name for p in allowed}
            query = (
                select(WorkTask, TaskAssignment, TaskSchedule, TaskExecution)
                .outerjoin(
                    TaskAssignment,
                    (TaskAssignment.task_id == WorkTask.id) & TaskAssignment.ended_at.is_(None),
                )
                .outerjoin(TaskSchedule, TaskSchedule.task_id == WorkTask.id)
                .outerjoin(TaskExecution, TaskExecution.task_id == WorkTask.id)
                .where(WorkTask.project_id.in_(names))
            )
            if not supervisor:
                query = query.where(TaskAssignment.account_id == actor.account_id)
            rows = s.execute(
                query.order_by(WorkTask.project_id, WorkTask.title, WorkTask.id).limit(MAX_ROWS + 1)
            ).all()
            if len(rows) > MAX_ROWS:
                raise ProjectError("report_too_large", 413)
            # Only authorized rows can influence counts, ordering, dates or export size.
            counts = Counter(t.status for t, *_ in rows)
            now = self.now().astimezone(UTC)
            dates = [(now.date() - timedelta(days=n)).isoformat() for n in reversed(range(7))]
            completed = Counter(
                utc(execution.completed_at)[:10]
                for _, _, _, execution in rows
                if execution and execution.completed_at
            )
            output = []
            for task, assignment, plan, execution in rows:
                confirmed = json.loads(plan.current) if plan else {}
                output.append(
                    {
                        "key": task.id,
                        "cells": [
                            names[task.project_id],
                            task.title,
                            assignment.display_name if assignment else "Unassigned",
                            task.status,
                            confirmed.get("starts_at") or "",
                            confirmed.get("due_at") or "",
                            str(execution.progress)
                            if execution and execution.progress is not None
                            else "",
                            utc(execution.completed_at)
                            if execution and execution.completed_at
                            else "",
                        ],
                    }
                )
            guard = permission_fingerprint(
                {
                    "issuer": actor.issuer,
                    "account": actor.account_id,
                    "role": actor.role,
                    "project": project_id,
                    "supervisor": supervisor,
                    "projects": sorted(names),
                    "tasks": sorted(t.id for t, *_ in rows),
                }
            )
            if read_actor(authority) != actor:
                raise ProjectError("report_access_denied", 403)
            return {
                "title": "Team work report"
                if project_id and supervisor
                else "Personal work report"
                if actor.role == "EMPLOYEE"
                else "Work report",
                "scope": "TEAM"
                if project_id and supervisor
                else "PERSONAL"
                if actor.role == "EMPLOYEE"
                else "COMPANY_WORK"
                if actor.role == "ADMIN"
                else "OWNED_PROJECTS",
                "generated_at": now.isoformat(),
                "guard": guard,
                "metrics": [
                    {"label": "Authorized tasks", "value": len(rows)},
                    {"label": "Completed", "value": counts["COMPLETED"]},
                    {"label": "Awaiting review", "value": counts["AWAITING_REVIEW"]},
                ],
                "distribution": [{"label": state, "value": counts[state]} for state in STATES],
                "trend": [{"label": d, "value": completed[d]} for d in dates],
                "columns": [
                    "Project",
                    "Task",
                    "Assignee",
                    "Status",
                    "Confirmed start (UTC)",
                    "Confirmed due (UTC)",
                    "Reported progress (%)",
                    "Completed at (UTC)",
                ],
                "rows": output,
                "note": (
                    "Current authorized tasks. Dates are the last confirmed schedule, "
                    "not a new forecast. Blank dates/progress mean not recorded. "
                    "Trend counts completions over seven UTC days."
                ),
            }
