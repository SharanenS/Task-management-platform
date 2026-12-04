"""Synthetic-issuer ownership race, responsibility counts and scoped cleanup."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from project_work.handover import HandoverService
from project_work.models import (
    Base,
    CalendarPreview,
    CalendarVersion,
    Project,
    ProjectOwnershipChange,
    ProjectPreview,
)
from project_work.projects import ProjectActor, ProjectError, ProjectService
from project_work.service import CalendarService
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import sessionmaker


def main():
    engine = create_engine(os.environ["PROJECT_WORK_DATABASE_URL"], hide_parameters=True)
    if engine.url.host != "project-work-db" or engine.url.database != "taskspace_project_work":
        raise ValueError("Wrong probe boundary")
    sessions = sessionmaker(engine)
    run = str(uuid4())
    issuer = "https://handover-probe.invalid/" + run
    actor_id = str(uuid4())
    actor = ProjectActor(issuer, actor_id, "ADMIN", "Owned probe " + run)
    targets = {str(uuid4()), str(uuid4())}
    barrier = Barrier(2)
    passed = False
    projects = ProjectService(sessions)
    handover = HandoverService(sessions)

    def authority():
        return actor

    def calendar_authority():
        return issuer, actor_id

    def eligible(id):
        assert id in targets
        return dict(
            account_id=id, display_name="Owned next owner " + run, role="MANAGER", active=True
        )

    try:
        with engine.connect() as c:
            assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        calendars = CalendarService(sessions)
        config = {
            "timezone": "Etc/UTC",
            "week": [
                dict(
                    weekday=i,
                    working=i <= 5,
                    opens="09:00" if i <= 5 else None,
                    closes="17:00" if i <= 5 else None,
                )
                for i in range(1, 8)
            ],
            "holidays": [],
            "exceptions": [],
        }
        preview = calendars.preview(calendar_authority, config)
        calendars.publish(
            calendar_authority,
            dict(request_id=str(uuid4()), preview_id=preview["preview_id"], confirm=True),
        )
        preview = projects.preview(
            authority,
            dict(
                name="Owned handover " + run,
                objectives="Synthetic handover race",
                deadline_date="2030-01-07",
            ),
        )
        project = projects.create(
            authority, dict(request_id=str(uuid4()), preview_id=preview["preview_id"], confirm=True)
        )
        commands = [
            dict(
                project_id=project["id"],
                version=project["version"],
                account_id=target,
                request_id=str(uuid4()),
                reason="Owned handover " + run,
                confirm=True,
            )
            for target in targets
        ]

        def attempt(value):
            barrier.wait()
            try:
                return handover.transfer(authority, eligible, value)
            except ProjectError as e:
                return e.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, commands))
        assert (
            sum(isinstance(r, dict) for r in results) == 1 and results.count("stale_project") == 1
        )
        current = projects.detail(authority, project["id"])
        assert (
            current["creator_id"] == actor_id
            and current["approved_deadline"] == project["approved_deadline"]
        )
        counts = handover.responsibilities(authority, current["owner_id"])
        assert counts == dict(owned_projects=1, active_tasks=0, active_appointments=0)
        with sessions() as s:
            assert (
                len(
                    s.scalars(
                        select(ProjectOwnershipChange).where(
                            ProjectOwnershipChange.issuer == issuer
                        )
                    ).all()
                )
                == 1
            )
        passed = True
    finally:
        with sessions() as s, s.begin():
            rows = s.scalars(select(Project).where(Project.issuer == issuer)).all()
            ids = [r.id for r in rows]
            history = s.scalars(
                select(ProjectOwnershipChange).where(ProjectOwnershipChange.issuer == issuer)
            ).all()
            assert all(r.creator_id == actor_id and run in r.name for r in rows)
            assert all(
                r.project_id in ids
                and r.actor_id == actor_id
                and r.owner_id in targets
                and run in r.reason
                for r in history
            )
            s.execute(
                delete(ProjectOwnershipChange).where(
                    ProjectOwnershipChange.id.in_([r.id for r in history])
                )
            )
            s.execute(delete(Project).where(Project.id.in_(ids)))
            for model in [ProjectPreview, CalendarVersion, CalendarPreview]:
                records = s.scalars(select(model).where(model.issuer == issuer)).all()
                assert all(r.actor_id == actor_id for r in records)
                s.execute(delete(model).where(model.id.in_([r.id for r in records])))
        with sessions() as s:
            assert not s.scalars(select(Project).where(Project.issuer == issuer)).all()
        engine.dispose()
    assert passed
    print(
        json.dumps(
            {
                "ownershipConcurrencyVerified": True,
                "commitmentsPreserved": True,
                "responsibilityCountsVerified": True,
                "scopedCleanupVerified": True,
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Handover PostgreSQL probe failed; private diagnostics omitted.")
        raise SystemExit(1)
