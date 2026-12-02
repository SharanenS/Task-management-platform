from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from project_work.models import CoordinationRecord, CoordinationResponse, ProjectMember
from project_work.projects import ProjectError
from sqlalchemy import select

from .test_coordination import arrange, eligible, request
from .test_domain import projects as projects
from .test_domain import setup as setup


def command(project, record, payload=None, **changes):
    return {
        "project_id": project["id"],
        "record_id": record["id"],
        "request_id": str(uuid4()),
        "version": record["version"],
        "payload": payload
        or {
            "progress": "Half finished",
            "blockers": "None",
            "next_steps": "Complete checks",
        },
        "confirm": True,
        "action": "RESPOND",
        **changes,
    }


def fixture(projects, kind="UPDATE"):
    service, sessions, owner, project, target = arrange(projects)
    row = service.create(
        lambda: owner,
        eligible,
        request(project, target, kind=kind, location="Cabin 2" if kind != "UPDATE" else ""),
    )
    actor = replace(owner, role="EMPLOYEE", account_id=target)
    return service, sessions, owner, project, actor, row


def test_response_is_private_idempotent_and_preserves_required_time(projects):
    service, sessions, owner, project, actor, row = fixture(projects)
    value = command(project, row)
    result = service.respond(lambda: actor, value)
    assert service.respond(lambda: actor, value) == result
    recipient = result["recipients"][0]
    assert recipient["acknowledgement"] == "ACKNOWLEDGED"
    assert recipient["response_state"] == "RESPONDED"
    assert result["due_at"] == row["due_at"]
    assert (
        service.workspace(lambda: owner, project["id"])["records"][0]["recipients"]
        == result["recipients"]
    )
    with sessions() as s:
        assert len(s.scalars(select(CoordinationResponse)).all()) == 1
    with pytest.raises(ProjectError, match="coordination_request_conflict"):
        service.respond(
            lambda: actor,
            {**value, "payload": {**value["payload"], "progress": "Changed"}},
        )
    with pytest.raises(ProjectError, match="coordination_already_responded"):
        service.respond(lambda: actor, command(project, row))


@pytest.mark.parametrize(
    "kind,payload",
    [
        ("MEETING", {"decision": "ACCEPT"}),
        (
            "CHECK_IN",
            {
                "decision": "ALTERNATIVE",
                "alternative_time": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
                "reason": "Another appointment",
            },
        ),
    ],
)
def test_meeting_responses_never_reschedule_original(projects, kind, payload):
    service, _, _, project, actor, row = fixture(projects, kind)
    result = service.respond(lambda: actor, command(project, row, payload))
    assert result["due_at"] == row["due_at"]
    assert result["recipients"][0]["response_state"] == "RESPONDED"


@pytest.mark.parametrize(
    "change",
    [
        {"role": "HR"},
        {"role": "ADMIN"},
        {"role": "MANAGER"},
        {"issuer": "https://foreign.invalid"},
        {"account_id": str(uuid4())},
    ],
)
def test_current_recipient_authority_is_required(projects, change):
    service, sessions, _, project, actor, row = fixture(projects)
    stranger = replace(actor, **change)
    with pytest.raises(ProjectError):
        service.respond(lambda: stranger, command(project, row))
    with pytest.raises(ProjectError):
        service.inbox(lambda: stranger, project["id"])
    with sessions() as s:
        assert s.scalar(select(CoordinationResponse)) is None


def test_revocation_blocks_reads_and_replay(projects):
    service, sessions, _, project, actor, row = fixture(projects)
    value = command(project, row)
    service.respond(lambda: actor, value)
    with sessions() as s:
        s.scalar(select(ProjectMember)).active = False
        s.commit()
    with pytest.raises(ProjectError):
        service.respond(lambda: actor, value)
    with pytest.raises(ProjectError):
        service.inbox(lambda: actor, project["id"])


def test_late_response_retains_overdue_and_rejects_stale_and_forged_identity(projects):
    service, sessions, _, project, actor, row = fixture(projects)
    with sessions() as s:
        s.get(CoordinationRecord, row["id"]).due_at = datetime.now(UTC) - timedelta(days=1)
        s.commit()
    with pytest.raises(ProjectError, match="coordination_stale"):
        service.respond(lambda: actor, command(project, row, version=99))
    with pytest.raises(ProjectError, match="invalid_coordination_response"):
        service.respond(
            lambda: actor,
            command(
                project,
                row,
                {
                    "progress": "x",
                    "blockers": "none",
                    "next_steps": "y",
                    "account_id": actor.account_id,
                },
            ),
        )
    result = service.respond(lambda: actor, command(project, row))
    assert result["overdue"] is True


def test_acknowledgement_precedes_response_without_satisfying_it(projects):
    service, _, _, project, actor, row = fixture(projects)
    value = command(project, row, action="ACKNOWLEDGE")
    value["payload"] = {}
    result = service.respond(lambda: actor, value)
    assert result["recipients"][0]["acknowledgement"] == "ACKNOWLEDGED"
    assert result["recipients"][0]["response_state"] == "PENDING"
    assert service.respond(lambda: actor, value) == result
    result = service.respond(lambda: actor, command(project, row))
    assert result["recipients"][0]["response_state"] == "RESPONDED"


def test_peer_with_membership_cannot_see_named_recipient_or_response(projects):
    from project_work.memberships import MembershipService

    from .test_memberships import appointment

    service, _, owner, project, actor, row = fixture(projects)
    peer = replace(actor, account_id=str(uuid4()))
    MembershipService(service.sessions).change(
        lambda: owner, eligible, appointment({**project, "version": 2}, peer.account_id)
    )
    service.respond(lambda: actor, command(project, row))
    assert service.inbox(lambda: peer, project["id"])["records"] == []
    with pytest.raises(ProjectError, match="coordination_not_found"):
        service.respond(lambda: peer, command(project, row))


def test_response_notification_uses_recorded_response_time_without_private_payload(projects):
    from project_work.notification_events import NotificationEvents

    service, sessions, _, project, actor, row = fixture(projects)
    reply = service.respond(lambda: actor, command(project, row))
    value = NotificationEvents(sessions).workspace(lambda: actor, lambda ids: [], project["id"])
    event = value["events"][0]
    assert event["kind"] == "COORDINATION_RESPONDED"
    assert event["created_at"] == reply["recipients"][0]["responded_at"]
    assert set(event) == {"id", "kind", "created_at"}
