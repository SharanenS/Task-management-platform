from uuid import uuid4

import pytest
from project_work.models import (
    ExtensionAssessment,
    ExtensionDecision,
    ExtensionRequest,
    WorkTask,
)
from sqlalchemy import select

from .fixture import extension_rows
from .test_domain import projects as projects
from .test_domain import setup as setup
from .test_extensions import assess, fixture


@pytest.mark.parametrize("kind", ["request", "assessment", "decision"])
def test_cleanup_refuses_foreign_extension_actors_and_keeps_history(projects, kind):
    f = fixture(projects)
    service, _, sessions, owner, leader, target, peer, project, task, *_ = f
    command = assess(f)
    if kind == "decision":
        from .test_tasks import directory

        service.decide(lambda: leader, directory, command)
    actors = {r.account_id for r in (owner, leader, target, peer)}
    with sessions() as session, session.begin():
        assert extension_rows(session, [project["id"]], actors)[ExtensionRequest]
        if kind == "request":
            session.scalar(select(ExtensionRequest)).assignee_id = str(uuid4())
        elif kind == "assessment":
            session.scalar(select(ExtensionAssessment)).actor_id = str(uuid4())
        else:
            session.scalar(select(ExtensionDecision)).actor_id = str(uuid4())
        session.flush()
        with pytest.raises(ValueError, match="ownership mismatch"):
            extension_rows(session, [project["id"]], actors)
        assert session.get(WorkTask, task["task_id"]) is not None
