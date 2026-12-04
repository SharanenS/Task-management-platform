"""Current-owner/ADMIN handover with immutable history and HR-safe counts."""

import hashlib
import json

from sqlalchemy import func, select

from .memberships import manages
from .models import (
    Project,
    ProjectMember,
    ProjectOwnershipChange,
    TaskAssignment,
    WorkTask,
)
from .projects import ProjectError, authorize, identifier, text_value
from .transactions import lock_company


class HandoverService:
    def __init__(self, sessions):
        self.sessions = sessions

    def responsibilities(self, authority, account_id):
        actor = authority()
        if actor.role not in {"HR", "ADMIN"}:
            raise ProjectError("project_access_denied", 403)
        with self.sessions() as s, s.begin():
            lock_company(s, actor.issuer)
            if authority() != actor:
                raise ProjectError("authority_changed", 403)
            if account_id is None:
                return {"owned_projects": 0, "active_tasks": 0, "active_appointments": 0}
            account_id = identifier(account_id)
            projects = select(Project.id).where(Project.issuer == actor.issuer)
            owned = s.scalar(
                select(func.count())
                .select_from(Project)
                .where(Project.issuer == actor.issuer, Project.owner_id == account_id)
            )
            tasks = s.scalar(
                select(func.count())
                .select_from(TaskAssignment)
                .join(WorkTask)
                .where(
                    WorkTask.project_id.in_(projects),
                    TaskAssignment.account_id == account_id,
                    TaskAssignment.ended_at.is_(None),
                    WorkTask.status.not_in(["COMPLETED", "CANCELLED"]),
                )
            )
            appointments = s.scalar(
                select(func.count())
                .select_from(ProjectMember)
                .where(
                    ProjectMember.project_id.in_(projects),
                    ProjectMember.issuer == actor.issuer,
                    ProjectMember.account_id == account_id,
                    ProjectMember.active.is_(True),
                )
            )
            return {
                "owned_projects": owned,
                "active_tasks": tasks,
                "active_appointments": appointments,
            }

    def history(self, authority, project_id):
        actor = authorize(authority)
        with self.sessions() as s:
            row = s.get(Project, identifier(project_id))
            if not row or row.issuer != actor.issuer or not manages(actor, row):
                raise ProjectError("project_not_found", 404)
            rows = s.scalars(
                select(ProjectOwnershipChange)
                .where(ProjectOwnershipChange.project_id == row.id)
                .order_by(ProjectOwnershipChange.created_at.desc(), ProjectOwnershipChange.id)
                .limit(26)
            ).all()
            return {
                "changes": [
                    {
                        "id": r.id,
                        "previous_owner_name": r.previous_owner_name,
                        "owner_name": r.owner_name,
                        "reason": r.reason,
                        "project_version": r.project_version,
                    }
                    for r in rows[:25]
                ],
                "has_more": len(rows) > 25,
            }

    def transfer(self, authority, directory, value):
        actor = authorize(authority)
        if value.get("confirm") is not True:
            raise ProjectError("confirmation_required", 400)
        if set(value) != {"request_id", "project_id", "version", "account_id", "reason", "confirm"}:
            raise ProjectError("invalid_handover", 400)
        project_id, target_id, request_id = [
            identifier(value.get(k)) for k in ("project_id", "account_id", "request_id")
        ]
        reason = text_value(value.get("reason"), 1000)
        intent = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
        with self.sessions() as s, s.begin():
            lock_company(s, actor.issuer)
            if authorize(authority) != actor:
                raise ProjectError("authority_changed", 403)
            row = s.get(Project, project_id)
            if not row or row.issuer != actor.issuer:
                raise ProjectError("project_not_found", 404)
            if not manages(actor, row):
                raise ProjectError("project_access_denied", 403)
            previous = s.scalar(
                select(ProjectOwnershipChange).where(
                    ProjectOwnershipChange.request_id == request_id
                )
            )
            if previous:
                if (
                    previous.issuer != actor.issuer
                    or previous.actor_id != actor.account_id
                    or previous.request_hash != intent
                ):
                    raise ProjectError("handover_replay_mismatch")
                return {"entity_id": row.id, "state": "COMPLETE"}
            if type(value.get("version")) is not int or value["version"] != row.version:
                raise ProjectError("stale_project")
            target = directory(target_id)
            if (
                target.get("account_id") != target_id
                or target.get("active") is not True
                or target.get("role") not in {"MANAGER", "ADMIN"}
            ):
                raise ProjectError("ineligible_project_owner")
            name = text_value(target.get("display_name"), 150)
            if row.owner_id == target_id:
                raise ProjectError("owner_unchanged")
            s.add(
                ProjectOwnershipChange(
                    issuer=actor.issuer,
                    project_id=row.id,
                    request_id=request_id,
                    request_hash=intent,
                    actor_id=actor.account_id,
                    previous_owner_id=row.owner_id,
                    previous_owner_name=row.owner_name,
                    owner_id=target_id,
                    owner_name=name,
                    reason=reason,
                    project_version=row.version + 1,
                )
            )
            row.owner_id, row.owner_name, row.version = target_id, name, row.version + 1
            return {"entity_id": row.id, "state": "COMPLETE"}
