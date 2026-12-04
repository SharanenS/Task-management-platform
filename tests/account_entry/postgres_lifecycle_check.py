"""Synthetic-issuer employment concurrency probe with exact scoped cleanup."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from people.lifecycle import EmploymentLifecycle
from people.management import ManagementError
from people.models import (
    Account,
    Base,
    CompanyRoleGrant,
    EmployeeProfile,
    EmploymentCase,
    EmploymentEvent,
)
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import sessionmaker
from taskspace_security.tokens import Identity


def main():
    engine = create_engine(os.environ["PEOPLE_DATABASE_URL"], hide_parameters=True)
    if engine.url.host != "people-db" or engine.url.database != "taskspace_people":
        raise ValueError("Wrong probe boundary")
    sessions = sessionmaker(engine)
    run = str(uuid4())
    issuer = "https://employment-probe.invalid/" + run
    account_id = str(uuid4())
    subject = str(uuid4())
    employee_id = str(uuid4())
    actor_profile = str(uuid4())
    barrier = Barrier(2)
    passed = False
    try:
        with engine.connect() as c:
            assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        with sessions() as s:
            assert s.scalar(select(Account.id).where(Account.issuer == issuer)) is None
            a = Account(
                id=account_id,
                issuer=issuer,
                subject=subject,
                active=True,
                grants=[CompanyRoleGrant(role="HR")],
            )
            a.profile = EmployeeProfile(
                id=actor_profile,
                issuer=issuer,
                display_name="Owned probe " + run,
                active=True,
                version=1,
            )
            s.add_all(
                [
                    a,
                    EmployeeProfile(
                        id=employee_id,
                        issuer=issuer,
                        display_name="Owned employee " + run,
                        active=True,
                        version=1,
                    ),
                ]
            )
            s.commit()
        actor = Identity(issuer, subject)
        service = EmploymentLifecycle(sessions)
        commands = [
            dict(
                request_id=str(uuid4()),
                action="OPEN",
                kind="ONBOARDING",
                employee_id=employee_id,
                employee_version=1,
                reason="Owned probe " + run,
                confirm=True,
            )
            for _ in range(2)
        ]

        def attempt(value):
            barrier.wait()
            try:
                return service.change(actor, value)
            except ManagementError as e:
                return e.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, commands))
        assert (
            sum(isinstance(r, dict) for r in results) == 1
            and results.count("employment_case_already_open") == 1
        )
        winning = next(c for c, r in zip(commands, results) if isinstance(r, dict))
        result = service.change(actor, winning)
        with sessions() as s:
            assert (
                len(s.scalars(select(EmploymentCase).where(EmploymentCase.issuer == issuer)).all())
                == 1
            )
            assert (
                len(
                    s.scalars(
                        select(EmploymentEvent).where(EmploymentEvent.actor_id == account_id)
                    ).all()
                )
                == 1
            )
            assert s.get(Account, account_id).grants[0].role == "HR"
        assert result["state"] == "OPEN"
        passed = True
    finally:
        with sessions() as s, s.begin():
            cases = s.scalars(select(EmploymentCase).where(EmploymentCase.issuer == issuer)).all()
            ids = [r.id for r in cases]
            events = s.scalars(
                select(EmploymentEvent).where(
                    EmploymentEvent.case_id.in_(ids) | (EmploymentEvent.actor_id == account_id)
                )
            ).all()
            assert all(r.employee_id == employee_id and run in r.reason for r in cases)
            assert all(
                r.case_id in ids and r.actor_id == account_id and run in r.note for r in events
            )
            s.execute(delete(EmploymentEvent).where(EmploymentEvent.id.in_([r.id for r in events])))
            s.execute(delete(EmploymentCase).where(EmploymentCase.id.in_(ids)))
            a = s.get(Account, account_id)
            if a:
                assert a.issuer == issuer and a.subject == subject
                s.execute(delete(CompanyRoleGrant).where(CompanyRoleGrant.account_id == account_id))
                s.execute(
                    delete(EmployeeProfile).where(
                        EmployeeProfile.id.in_([employee_id, actor_profile]),
                        EmployeeProfile.issuer == issuer,
                    )
                )
                s.execute(delete(Account).where(Account.id == account_id, Account.issuer == issuer))
        with sessions() as s:
            assert (
                not s.scalars(select(EmploymentCase).where(EmploymentCase.issuer == issuer)).all()
                and not s.scalars(select(Account).where(Account.issuer == issuer)).all()
            )
        engine.dispose()
    assert passed
    print(
        json.dumps(
            {
                "employmentOpenCaseRaceVerified": True,
                "exactReplayVerified": True,
                "rolesUnchanged": True,
                "scopedCleanupVerified": True,
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Employment PostgreSQL probe failed; private diagnostics omitted.")
        raise SystemExit(1)
