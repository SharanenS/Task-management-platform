"""Approved runtime only: synthetic-issuer schedule races and exact cleanup."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from project_work.extensions import ExtensionService
from project_work.memberships import MembershipService
from project_work.models import (
    Base,
    CalendarPreview,
    CalendarVersion,
    DeliveryAssessment,
    DeliveryState,
    ExtensionAssessment,
    ExtensionDecision,
    ExtensionRequest,
    Project,
    ProjectMember,
    ProjectMembershipChange,
    ProjectPreview,
    ScheduleChange,
    SchedulePreview,
    TaskAssignment,
    TaskChange,
    TaskDependency,
    TaskExecution,
    TaskReviewDecision,
    TaskSchedule,
    TaskSubmission,
    WorkTask,
)
from project_work.projects import ProjectActor, ProjectError, ProjectService
from project_work.scheduling import SchedulingService
from project_work.service import CalendarService
from project_work.tasks import TaskService
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import sessionmaker


def main():
    engine = create_engine(os.environ["PROJECT_WORK_DATABASE_URL"], hide_parameters=True)
    if engine.url.host != "project-work-db" or engine.url.database != "taskspace_project_work":
        raise ValueError("Wrong database boundary")
    sessions = sessionmaker(engine)
    run = str(uuid4())
    issuer = "https://s14-probe.invalid/" + run
    owner = ProjectActor(issuer, str(uuid4()), "ADMIN", "Probe owner")
    leader = ProjectActor(issuer, str(uuid4()), "EMPLOYEE", "Probe leader")
    employee = ProjectActor(issuer, str(uuid4()), "EMPLOYEE", "Probe employee")
    actors = {owner.account_id, leader.account_id, employee.account_id}
    stage, failed = "schema parity", False

    def directory(values):
        return [
            {
                "account_id": v,
                "display_name": "Owned " + run,
                "role": "EMPLOYEE",
                "active": True,
            }
            for v in values
            if v in actors - {owner.account_id}
        ]

    try:
        with engine.connect() as connection:
            assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
        stage = "owned calendar and project"
        calendar = CalendarService(sessions)
        config = {
            "timezone": "Asia/Colombo",
            "week": [
                {
                    "weekday": i,
                    "working": i < 6,
                    "opens": "09:00" if i < 6 else None,
                    "closes": "17:00" if i < 6 else None,
                }
                for i in range(1, 8)
            ],
            "holidays": [],
            "exceptions": [],
        }

        def authority():
            return issuer, owner.account_id

        preview = calendar.preview(authority, config)
        calendar.publish(
            authority,
            {
                "request_id": str(uuid4()),
                "preview_id": preview["preview_id"],
                "confirm": True,
            },
        )
        work = ProjectService(sessions)
        preview = work.preview(
            lambda: owner,
            {
                "name": "Owned " + run,
                "objectives": "Schedule probe " + run,
                "deadline_date": "2030-12-31",
            },
        )
        project = work.create(
            lambda: owner,
            {
                "request_id": str(uuid4()),
                "preview_id": preview["preview_id"],
                "confirm": True,
            },
        )
        original = project["approved_deadline"]
        members = MembershipService(sessions)
        for actor, responsibility in ((leader, "LEADER"), (employee, "CONTRIBUTOR")):
            project["version"] = members.change(
                lambda: owner,
                lambda account: directory([account])[0],
                {
                    "project_id": project["id"],
                    "version": project["version"],
                    "request_id": str(uuid4()),
                    "account_id": actor.account_id,
                    "action": "appoint",
                    "responsibility": responsibility,
                    "duties": "Owned " + run,
                    "confirm": True,
                },
            )["version"]
        task_service = TaskService(sessions)
        tasks = []
        for i in range(2):
            task = task_service.change(
                lambda: leader,
                directory,
                {
                    "project_id": project["id"],
                    "project_version": project["version"],
                    "request_id": str(uuid4()),
                    "action": "CREATE",
                    "task_id": None,
                    "version": 0,
                    "title": "Owned task " + str(i),
                    "instructions": "Owned " + run,
                    "acceptance_criteria": "Owned " + run,
                    "assignee_id": employee.account_id,
                    "reason": "Owned " + run,
                    "confirm": True,
                },
            )
            tasks.append(task)
            project["version"] = task["project_version"]
        service = SchedulingService(sessions, lambda: datetime(2029, 1, 1, tzinfo=UTC))

        def plan(index, duration, dependencies=None):
            current = task_service.workspace(lambda: leader, project["id"])
            target = next(t for t in current["tasks"] if t["id"] == tasks[index]["task_id"])
            return service.preview(
                lambda: leader,
                directory,
                {
                    "project_id": project["id"],
                    "project_version": current["project"]["version"],
                    "task_id": target["id"],
                    "version": target["details"]["version"],
                    "requested_start": "2030-01-04",
                    "duration": duration,
                    "prerequisites": dependencies or [],
                    "reason": "Owned " + run,
                },
            )

        def command(preview):
            return {
                "project_id": project["id"],
                "preview_id": preview["preview_id"],
                "request_id": str(uuid4()),
                "confirm": True,
            }

        stage = "extension requests and impact"
        for index in range(2):
            service.commit(lambda: leader, directory, command(plan(index, 2)))
        extension = ExtensionService(sessions, lambda: datetime(2029, 1, 1, tzinfo=UTC))
        current = task_service.workspace(lambda: leader, project["id"])
        task = current["tasks"][0]
        requested = extension.request(
            lambda: employee,
            directory,
            {
                "project_id": project["id"],
                "task_id": task["id"],
                "version": task["details"]["version"],
                "project_version": current["project"]["version"],
                "request_id": str(uuid4()),
                "days": 2,
                "reason": "Owned " + run,
                "confirm": True,
            },
        )
        workspace = extension.workspace(lambda: leader, directory, project["id"])
        extension.assess(
            lambda: leader,
            directory,
            {
                "project_id": project["id"],
                "extension_id": requested["extension_id"],
                "version": requested["version"],
                "project_version": workspace["project"]["version"],
                "reason": "Owned " + run,
                "affected_team": "Owned " + run,
                "confirm": True,
            },
        )
        workspace = extension.workspace(lambda: leader, directory, project["id"])
        row = workspace["requests"][0]
        shared = {
            "project_id": project["id"],
            "extension_id": row["id"],
            "assessment_id": row["assessment_id"],
            "version": row["version"],
            "project_version": workspace["project"]["version"],
            "outcome": "APPROVE",
            "reason": "Owned " + run,
            "self_confirm": False,
            "owner_preview_id": None,
            "confirm": True,
        }
        commands = [{**shared, "request_id": str(uuid4())} for _ in range(2)]
        stage = "competing extension approvals"
        barrier = Barrier(2)

        def compete(value):
            barrier.wait()
            try:
                return (
                    "saved",
                    extension.decide(lambda: leader, directory, value),
                    value,
                )
            except ProjectError as error:
                return (error.code, None, value)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(compete, commands))
        assert sorted(r[0] for r in outcomes) == ["saved", "stale_extension"]
        winner = next(r for r in outcomes if r[0] == "saved")
        assert extension.decide(lambda: leader, directory, winner[2]) == winner[1]
        with sessions() as session:
            decision = session.scalar(
                select(ExtensionDecision).where(ExtensionDecision.extension_id == row["id"])
            )
            assert decision and not decision.self_approval and not decision.fallback_id
            schedule = session.get(TaskSchedule, task["id"])
            assert schedule.duration == 4 and json.loads(schedule.original)["duration"] == 2
            assert session.get(Project, project["id"]).approved_deadline.isoformat() == original
        print(
            json.dumps(
                {
                    "kind": "passed",
                    "race_winners": 1,
                    "replay_verified": True,
                    "original_schedule_preserved": True,
                    "original_deadline_preserved": True,
                }
            ),
            flush=True,
        )
    except Exception:
        failed = True
        print(json.dumps({"kind": "failure", "stage": stage}), flush=True)
    finally:
        try:
            with sessions() as session, session.begin():
                projects = session.scalars(select(Project).where(Project.issuer == issuer)).all()
                if any(
                    p.creator_id != owner.account_id or p.name != "Owned " + run for p in projects
                ):
                    raise ValueError("Foreign project")
                pids = [p.id for p in projects]
                tasks_owned = session.scalars(
                    select(WorkTask).where(WorkTask.project_id.in_(pids))
                ).all()
                if any(t.creator_id not in actors for t in tasks_owned):
                    raise ValueError("Foreign task")
                tids = [t.id for t in tasks_owned]
                for model in (TaskChange, TaskAssignment):
                    owned_rows = session.scalars(select(model).where(model.task_id.in_(tids))).all()
                    if any(r.actor_id not in actors for r in owned_rows):
                        raise ValueError("Foreign task actor")
                    if model is TaskAssignment and any(
                        r.account_id not in actors for r in owned_rows
                    ):
                        raise ValueError("Foreign assignee")
                appointments = session.scalars(
                    select(ProjectMember).where(ProjectMember.project_id.in_(pids))
                ).all()
                if any(r.account_id not in actors for r in appointments):
                    raise ValueError("Foreign appointment")
                changes = session.scalars(
                    select(ProjectMembershipChange).where(
                        ProjectMembershipChange.project_id.in_(pids)
                    )
                ).all()
                if any(
                    r.actor_id != owner.account_id or r.target_id not in actors for r in changes
                ):
                    raise ValueError("Foreign membership history")
                previews = session.scalars(
                    select(ProjectPreview).where(ProjectPreview.issuer == issuer)
                ).all()
                if any(r.actor_id != owner.account_id for r in previews):
                    raise ValueError("Foreign project preview")
                for model in (ScheduleChange, SchedulePreview):
                    rows = session.scalars(select(model).where(model.project_id.in_(pids))).all()
                    if any(r.actor_id not in actors for r in rows):
                        raise ValueError("Foreign schedule actor")
                edges = session.scalars(
                    select(TaskDependency).where(
                        TaskDependency.task_id.in_(tids) | TaskDependency.prerequisite_id.in_(tids)
                    )
                ).all()
                if any(e.task_id not in tids or e.prerequisite_id not in tids for e in edges):
                    raise ValueError("Foreign dependency")
                extensions = session.scalars(
                    select(ExtensionRequest).where(ExtensionRequest.task_id.in_(tids))
                ).all()
                assignment_map = {
                    r.id: r
                    for r in session.scalars(
                        select(TaskAssignment).where(TaskAssignment.task_id.in_(tids))
                    )
                }
                if any(
                    r.assignee_id not in actors
                    or r.assignment_id not in assignment_map
                    or assignment_map[r.assignment_id].task_id != r.task_id
                    or assignment_map[r.assignment_id].account_id != r.assignee_id
                    for r in extensions
                ):
                    raise ValueError("Foreign extension request")
                extension_ids = {r.id for r in extensions}
                impacts = session.scalars(
                    select(ExtensionAssessment).where(
                        ExtensionAssessment.extension_id.in_(extension_ids)
                    )
                ).all()
                for r in impacts:
                    delivery = session.get(DeliveryAssessment, r.delivery_assessment_id)
                    if r.actor_id not in actors or not delivery or delivery.project_id not in pids:
                        raise ValueError("Foreign extension impact")
                impact_ids = {r.id for r in impacts}
                decisions = session.scalars(
                    select(ExtensionDecision).where(
                        ExtensionDecision.extension_id.in_(extension_ids)
                    )
                ).all()
                if any(
                    r.actor_id not in actors
                    or r.assessment_id not in impact_ids
                    or r.fallback_id
                    or r.owner_decision_id
                    for r in decisions
                ):
                    raise ValueError("Foreign extension decision")
                for r in decisions:
                    change = session.get(ScheduleChange, r.schedule_change_id)
                    if not change or change.project_id not in pids or change.actor_id not in actors:
                        raise ValueError("Foreign extension schedule")
                session.execute(
                    delete(ExtensionDecision).where(
                        ExtensionDecision.extension_id.in_(extension_ids)
                    )
                )
                session.execute(
                    delete(ExtensionAssessment).where(
                        ExtensionAssessment.extension_id.in_(extension_ids)
                    )
                )
                session.execute(
                    delete(ExtensionRequest).where(ExtensionRequest.id.in_(extension_ids))
                )
                submissions = session.scalars(
                    select(TaskSubmission).where(TaskSubmission.task_id.in_(tids))
                ).all()
                if any(r.submitter_id not in actors for r in submissions):
                    raise ValueError("Foreign submission actor")
                assignment_ids = {
                    r.id
                    for r in session.scalars(
                        select(TaskAssignment).where(TaskAssignment.task_id.in_(tids))
                    )
                }
                if any(r.assignment_id not in assignment_ids for r in submissions):
                    raise ValueError("Foreign submission assignment")
                submission_ids = [r.id for r in submissions]
                decisions = session.scalars(
                    select(TaskReviewDecision).where(
                        TaskReviewDecision.submission_id.in_(submission_ids)
                    )
                ).all()
                if any(r.actor_id not in actors or r.fallback_id is not None for r in decisions):
                    raise ValueError("Foreign review decision")
                session.execute(
                    delete(TaskReviewDecision).where(
                        TaskReviewDecision.submission_id.in_(submission_ids)
                    )
                )
                session.execute(delete(TaskSubmission).where(TaskSubmission.id.in_(submission_ids)))
                session.execute(delete(TaskExecution).where(TaskExecution.task_id.in_(tids)))
                for model in (
                    ScheduleChange,
                    SchedulePreview,
                    DeliveryAssessment,
                    DeliveryState,
                ):
                    session.execute(delete(model).where(model.project_id.in_(pids)))
                for model in (TaskDependency, TaskSchedule, TaskChange, TaskAssignment):
                    session.execute(delete(model).where(model.task_id.in_(tids)))
                session.execute(delete(WorkTask).where(WorkTask.id.in_(tids)))
                for model in (ProjectMembershipChange, ProjectMember):
                    session.execute(delete(model).where(model.project_id.in_(pids)))
                session.execute(delete(Project).where(Project.id.in_(pids)))
                session.execute(delete(ProjectPreview).where(ProjectPreview.issuer == issuer))
                versions = session.scalars(
                    select(CalendarVersion).where(CalendarVersion.issuer == issuer)
                ).all()
                if any(v.actor_id != owner.account_id for v in versions):
                    raise ValueError("Foreign calendar actor")
                session.execute(delete(CalendarVersion).where(CalendarVersion.issuer == issuer))
                session.execute(delete(CalendarPreview).where(CalendarPreview.issuer == issuer))
                session.flush()
                assert not session.scalar(select(Project.id).where(Project.issuer == issuer))
                assert not session.scalar(select(WorkTask.id).where(WorkTask.id.in_(tids)))
                assert not session.scalar(
                    select(CalendarVersion.id).where(CalendarVersion.issuer == issuer)
                )
                assert not session.scalar(
                    select(ScheduleChange.id).where(ScheduleChange.project_id.in_(pids))
                )
            with sessions() as session:
                assert not session.scalar(
                    select(TaskReviewDecision.id).where(
                        TaskReviewDecision.submission_id.in_(submission_ids)
                    )
                )
                assert not session.scalar(
                    select(TaskSubmission.id).where(TaskSubmission.task_id.in_(tids))
                )
                assert not session.scalar(
                    select(TaskExecution.task_id).where(TaskExecution.task_id.in_(tids))
                )
                for model in (
                    ScheduleChange,
                    SchedulePreview,
                    DeliveryAssessment,
                    DeliveryState,
                ):
                    assert not session.scalar(
                        select(model.project_id).where(model.project_id.in_(pids))
                    )
                for model in (TaskDependency, TaskSchedule, TaskChange, TaskAssignment):
                    assert not session.scalar(select(model.task_id).where(model.task_id.in_(tids)))
                assert not session.scalar(
                    select(CalendarPreview.id).where(CalendarPreview.issuer == issuer)
                )
                assert not session.scalar(
                    select(ExtensionRequest.id).where(ExtensionRequest.task_id.in_(tids))
                )
                assert not session.scalar(
                    select(ExtensionAssessment.id).where(
                        ExtensionAssessment.extension_id.in_(extension_ids)
                    )
                )
                assert not session.scalar(
                    select(ExtensionDecision.id).where(
                        ExtensionDecision.extension_id.in_(extension_ids)
                    )
                )
            print(json.dumps({"kind": "cleanup", "verified": True}), flush=True)
        except Exception:
            failed = True
            print(json.dumps({"kind": "cleanup", "verified": False}), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
