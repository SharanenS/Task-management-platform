"""Employee-only personal projections with structurally public colleague summaries."""

import json

from sqlalchemy import func, select

from .models import (
    Project,
    ProjectMember,
    TaskAssignment,
    TaskChange,
    TaskExecution,
    TaskReviewDecision,
    TaskSchedule,
    TaskSubmission,
    WorkTask,
)
from .projects import ProjectError, identifier, project_view, utc
from .scheduling import SchedulingService


class PersonalWorkService:
    def __init__(self, sessions, now=None):
        self.sessions = sessions
        self.scheduling = SchedulingService(sessions, now)
        self.tasks = self.scheduling.tasks

    def projects(self, authority, page=0, search=""):
        actor = authority()
        if actor.role != "EMPLOYEE":
            raise ProjectError("personal_work_denied", 403)
        page = self.page(page)
        if not isinstance(search, str) or len(search) > 100:
            raise ProjectError("invalid_page", 400)
        with self.sessions() as session:
            # Empty membership is a legitimate empty personal workspace, never project authority.
            allowed = select(ProjectMember.project_id).where(
                ProjectMember.issuer == actor.issuer,
                ProjectMember.account_id == actor.account_id,
                ProjectMember.active.is_(True),
            )
            rows = session.scalars(
                select(Project)
                .where(
                    Project.issuer == actor.issuer,
                    Project.id.in_(allowed),
                    func.lower(Project.name).contains(search.lower(), autoescape=True),
                )
                .order_by(Project.created_at.desc(), Project.id)
                .offset(page * 25)
                .limit(26)
            ).all()
            return {
                "projects": [project_view(r) for r in rows[:25]],
                "has_more": len(rows) > 25,
            }

    def scope(self, session, authority, project_id):
        actor, project, leader, _ = self.tasks.scope(session, authority, project_id)
        if actor.role != "EMPLOYEE":
            raise ProjectError("personal_work_denied", 403)
        return actor, project, leader

    @staticmethod
    def page(value):
        if type(value) is not int or not 0 <= value <= 10000:
            raise ProjectError("invalid_page", 400)
        return value

    @staticmethod
    def public(task, assignment):
        # Never serialize a task model, schedule, execution, history or opaque JSON here.
        return {
            "id": task.id,
            "title": task.title,
            "assignee_name": assignment.display_name if assignment else None,
            "status": task.status,
        }

    def personal(self, session, task, actor, project, results):
        assignment = self.tasks.assignment(session, task)
        if not assignment or assignment.account_id != actor.account_id:
            raise ProjectError("personal_task_not_found", 404)
        plan = session.get(TaskSchedule, task.id)
        point = results[task.id]
        original = json.loads(plan.original) if plan else None
        execution = session.get(TaskExecution, task.id)
        prerequisites = []
        for task_id in point["prerequisites"]:
            prerequisite = session.get(WorkTask, task_id)
            if not prerequisite or prerequisite.project_id != project.id:
                raise ProjectError("personal_task_not_found", 404)
            prerequisites.append(
                self.public(prerequisite, self.tasks.assignment(session, prerequisite))
            )
        return {
            **self.public(task, assignment),
            "instructions": task.instructions,
            "acceptance_criteria": task.acceptance_criteria,
            "assigned_at": utc(assignment.started_at),
            "requested_start": plan.requested_start if plan else None,
            "duration": plan.duration if plan else None,
            "starts_at": point["starts_at"],
            "due_at": point["due_at"],
            "original_starts_at": original["starts_at"] if original else None,
            "original_due_at": original["due_at"] if original else None,
            "readiness": point["readiness"],
            "issue": point["issue"],
            "prerequisites": prerequisites,
            "progress": execution.progress if execution else None,
            "blocker": execution.blocker if execution else None,
            "started_at": utc(execution.started_at) if execution else None,
            "completed_at": utc(execution.completed_at)
            if execution and execution.completed_at
            else None,
        }

    def results(self, session, project, directory):
        nodes, config = self.scheduling.network(session, project, directory)
        return {r["id"]: r for r in self.scheduling.calculate(config, nodes)["tasks"]}

    def workspace(self, authority, directory, project_id, page=0, colleague_page=0):
        page, colleague_page = self.page(page), self.page(colleague_page)
        with self.sessions() as session:
            actor, project, leader = self.scope(session, authority, project_id)
            # Select ownership before pagination. Peer private values cannot affect ordering,
            # search, page boundaries, counts or this projection's shape.
            query = (
                select(WorkTask, TaskAssignment)
                .outerjoin(
                    TaskAssignment,
                    (TaskAssignment.task_id == WorkTask.id) & TaskAssignment.ended_at.is_(None),
                )
                .where(WorkTask.project_id == project.id)
                .order_by(WorkTask.title, WorkTask.id)
            )
            own = session.execute(
                query.where(TaskAssignment.account_id == actor.account_id)
                .offset(page * 25)
                .limit(26)
            ).all()
            peers = session.execute(
                query.where(
                    (TaskAssignment.account_id != actor.account_id)
                    | TaskAssignment.account_id.is_(None)
                )
                .offset(colleague_page * 25)
                .limit(26)
            ).all()
            results = self.results(session, project, directory) if own else {}
            return {
                "project": project_view(project),
                "is_leader": leader,
                "has_more": len(own) > 25,
                "has_more_colleagues": len(peers) > 25,
                "tasks": [self.personal(session, t, actor, project, results) for t, _ in own[:25]],
                "colleagues": [self.public(t, a) for t, a in peers[:25]],
            }

    def detail(self, authority, directory, project_id, task_id):
        with self.sessions() as session:
            actor, project, _ = self.scope(session, authority, project_id)
            task = session.get(WorkTask, identifier(task_id))
            assignment = self.tasks.assignment(session, task) if task else None
            if (
                not task
                or task.project_id != project.id
                or not assignment
                or assignment.account_id != actor.account_id
            ):
                raise ProjectError("personal_task_not_found", 404)
            personal = self.personal(
                session, task, actor, project, self.results(session, project, directory)
            )
            return {
                "project": project_view(project),
                "task": personal,
                "version": task.version,
                "can_act": task.status == "IN_PROGRESS"
                or (task.status == "PENDING" and personal["readiness"] == "READY"),
                **self.execution_history(session, task, actor, assignment),
            }

    def execution_history(self, session, task, actor, assignment):
        # Called only after exact current-assignee authorization; never used for peer summaries.
        changes = session.scalars(
            select(TaskChange)
            .where(
                TaskChange.task_id == task.id,
                TaskChange.actor_id == actor.account_id,
                TaskChange.action.in_(["START", "PROGRESS", "SUBMIT"]),
            )
            .order_by(TaskChange.task_version.desc())
            .limit(26)
        ).all()
        submissions = session.scalars(
            select(TaskSubmission)
            .where(
                TaskSubmission.task_id == task.id,
                TaskSubmission.assignment_id == assignment.id,
                TaskSubmission.submitter_id == actor.account_id,
            )
            .order_by(TaskSubmission.task_version.desc())
            .limit(26)
        ).all()
        decisions = {
            r.submission_id: r
            for r in session.scalars(
                select(TaskReviewDecision).where(
                    TaskReviewDecision.submission_id.in_([r.id for r in submissions[:25]])
                )
            )
        }
        history = []
        for row in changes[:25]:
            snapshot = json.loads(row.after)
            history.append(
                {
                    "id": row.id,
                    "action": row.action,
                    "note": row.reason,
                    "actor_name": row.actor_name,
                    "created_at": utc(row.created_at),
                    "progress": snapshot["progress"],
                    "blocker": snapshot["blocker"],
                    "status": snapshot["status"],
                }
            )
        own_submissions = []
        for row in submissions[:25]:
            decision = decisions.get(row.id)
            own_submissions.append(
                {
                    "id": row.id,
                    "summary": row.summary,
                    "submitted_at": utc(row.submitted_at),
                    "pending": row.closed_at is None,
                    "decision": {
                        "actor_name": decision.actor_name,
                        "outcome": decision.outcome,
                        "feedback": decision.feedback,
                        "self_approval": decision.self_approval,
                        "fallback_id": decision.fallback_id,
                        "decided_at": utc(decision.decided_at),
                    }
                    if decision
                    else None,
                }
            )
        return {
            "work_history": history,
            "submissions": own_submissions,
            "has_more_history": len(changes) > 25,
            "has_more_submissions": len(submissions) > 25,
        }
