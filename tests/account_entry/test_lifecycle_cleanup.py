import importlib.util
import io
import json
from pathlib import Path
from uuid import UUID, uuid4, uuid5

import pytest
from people.models import (
    Account,
    Base,
    CompanyRoleGrant,
    EmployeeProfile,
    EmploymentCase,
    EmploymentEvent,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

ISSUER = "http://127.0.0.1:8180/realms/taskspace-portals"


@pytest.fixture
def owned_case(tmp_path, monkeypatch):
    run = str(uuid4())
    subject = str(uuid4())
    url = "sqlite:///" + str(tmp_path / "cleanup.sqlite")
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        actor = Account(
            id=run,
            issuer=ISSUER,
            subject=subject,
            active=True,
            grants=[CompanyRoleGrant(role="HR")],
        )
        actor.profile = EmployeeProfile(
            id=str(uuid5(UUID(run), "employee-profile")),
            issuer=ISSUER,
            display_name="Acceptance Account",
            active=True,
            version=1,
        )
        outsider = Account(
            issuer=ISSUER, subject=str(uuid4()), active=True, grants=[CompanyRoleGrant(role="HR")]
        )
        outsider.profile = EmployeeProfile(
            issuer=ISSUER, display_name="Preserved colleague", active=True, version=1
        )
        s.add_all([actor, outsider])
        s.flush()
        case = EmploymentCase(
            issuer=ISSUER,
            employee_id=actor.profile.id,
            kind="ONBOARDING",
            state="OPEN",
            access_state="NONE",
            version=1,
            employee_version=1,
            reason="S19 " + run,
        )
        preserved = EmploymentCase(
            issuer=ISSUER,
            employee_id=outsider.profile.id,
            kind="TRANSFER",
            state="COMPLETE",
            access_state="NONE",
            version=2,
            employee_version=1,
            reason="Preserved history",
        )
        s.add_all([case, preserved])
        s.flush()
        event = EmploymentEvent(
            case_id=case.id,
            request_id=str(uuid4()),
            request_hash="hash",
            actor_id=run,
            actor_name="Owned",
            action="OPEN",
            note="S19 " + run,
            before="{}",
            after="{}",
        )
        saved = EmploymentEvent(
            case_id=preserved.id,
            request_id=str(uuid4()),
            request_hash="hash",
            actor_id=outsider.id,
            actor_name="Preserved",
            action="COMPLETE",
            note="Preserved history",
            before="{}",
            after="{}",
        )
        s.add_all([event, saved])
        s.commit()
        ids = (case.id, preserved.id, event.id, saved.id, outsider.id)
    monkeypatch.setenv("PEOPLE_DATABASE_URL", url)
    monkeypatch.setattr(
        "sys.stdin",
        io.StringIO(
            json.dumps(
                dict(runId=run, subject=subject, username="s1-" + run, action="lifecycle_cleanup")
            )
        ),
    )
    spec = importlib.util.spec_from_file_location(
        "scoped_lifecycle_fixture", Path(__file__).with_name("fixture.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module, engine, ids
    engine.dispose()


def test_cleanup_refuses_an_outside_actor_and_keeps_all_rows(owned_case):
    fixture, engine, (case, preserved, event, saved, outsider) = owned_case
    with Session(engine) as s:
        s.get(EmploymentEvent, event).actor_id = outsider
        s.commit()
    with pytest.raises(ValueError, match="ownership mismatch"):
        fixture.main()
    with Session(engine) as s:
        assert s.get(EmploymentCase, case) and s.get(EmploymentCase, preserved)
        assert s.get(EmploymentEvent, event) and s.get(EmploymentEvent, saved)


def test_cleanup_removes_only_verified_case_and_preserves_unrelated_history(owned_case, capsys):
    fixture, engine, (case, preserved, event, saved, outsider) = owned_case
    fixture.main()
    assert json.loads(capsys.readouterr().out)["cleaned"] is True
    with Session(engine) as s:
        assert s.get(EmploymentCase, case) is None and s.get(EmploymentEvent, event) is None
        assert s.get(EmploymentCase, preserved).reason == "Preserved history"
        assert s.get(EmploymentEvent, saved).note == "Preserved history"
        assert s.get(Account, outsider).active
