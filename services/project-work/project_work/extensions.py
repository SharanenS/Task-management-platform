"""Version-fenced extension assessment, schedule revision and atomic owner decisions."""

import json
from copy import deepcopy
from datetime import UTC, datetime

from sqlalchemy import select

from .coordination import fingerprint
from .delivery_inputs import (
    advance_schedule,
    open_escalation,
    record_assessment,
    refresh_escalation,
)
from .memberships import manages
from .models import (
    DeliveryState,
    ExtensionAssessment,
    ExtensionDecision,
    ExtensionRequest,
    OwnerEscalation,
    ReviewFallback,
    ScheduleChange,
    SchedulePreview,
    TaskSchedule,
    WorkTask,
)
from .owner_decisions import OwnerDecisionService
from .projects import ProjectError, identifier, project_view, utc
from .review_fallbacks import ReviewFallbackService
from .reviews import ReviewService
from .scheduling import SchedulingService, encode
from .tasks import content


class ExtensionService:
    def __init__(self, sessions, now=None):
        self.sessions = sessions
        self.now = now or (lambda: datetime.now(UTC))
        self.reviews = ReviewService(sessions, self.now)
        self.tasks = self.reviews.tasks
        self.scheduling = SchedulingService(sessions, self.now)
        self.owners = OwnerDecisionService(sessions, self.now)
        self.fallbacks = ReviewFallbackService(sessions, {"ADMIN", "MANAGER"}, self.now)

    def scope(self, session, authority, project_id):
        return self.reviews.locked(session, authority, project_id)

    def locate(self, session, project, extension_id):
        row = session.get(ExtensionRequest, identifier(extension_id))
        task = session.get(WorkTask, row.task_id) if row else None
        if not task or task.project_id != project.id:
            raise ProjectError("extension_not_found", 404)
        return row, task

    def bound(self, session, project, extension_id, directory, mutable=True):
        row, task = self.locate(session, project, extension_id)
        assignment = self.tasks.assignment(session, task)
        if (
            not assignment
            or assignment.id != row.assignment_id
            or assignment.account_id != row.assignee_id
        ):
            raise ProjectError("extension_assignment_changed")
        self.tasks.member(session, project, row.assignee_id, directory)
        if mutable and (row.status != "PENDING" or task.status not in {"PENDING", "IN_PROGRESS"}):
            raise ProjectError("extension_not_actionable")
        return row, task

    def request(self, authority, directory, value):
        if (
            set(value)
            != {
                "project_id",
                "task_id",
                "project_version",
                "version",
                "request_id",
                "days",
                "reason",
                "confirm",
            }
            or value["confirm"] is not True
            or type(value["days"]) is not int
            or not 1 <= value["days"] <= 3660
            or type(value["version"]) is not int
            or type(value["project_version"]) is not int
        ):
            raise ProjectError("invalid_extension", 400)
        value = {
            **value,
            "request_id": identifier(value["request_id"]),
            "reason": content(value["reason"], 2000),
        }
        with self.sessions() as session, session.begin():
            actor, project, _, _ = self.scope(session, authority, value["project_id"])
            task = self.reviews.task(session, project, value["task_id"])
            assignment = self.tasks.assignment(session, task)
            if (
                actor.role != "EMPLOYEE"
                or not assignment
                or assignment.account_id != actor.account_id
            ):
                raise ProjectError("extension_request_denied", 403)
            self.tasks.member(session, project, actor.account_id, directory)
            prior = session.scalar(
                select(ExtensionRequest).where(ExtensionRequest.request_id == value["request_id"])
            )
            if prior:
                if (
                    prior.task_id != task.id
                    or prior.assignee_id != actor.account_id
                    or prior.request_hash != fingerprint(value)
                ):
                    raise ProjectError("extension_request_conflict")
                return {"extension_id": prior.id, "version": 1}
            if task.version != value["version"] or project.version != value["project_version"]:
                raise ProjectError("stale_extension")
            if task.status not in {"PENDING", "IN_PROGRESS"} or not session.get(
                TaskSchedule, task.id
            ):
                raise ProjectError("extension_not_actionable")
            if session.scalar(
                select(ExtensionRequest.id).where(
                    ExtensionRequest.task_id == task.id,
                    ExtensionRequest.closed_at.is_(None),
                )
            ):
                raise ProjectError("extension_already_pending")
            if session.get(TaskSchedule, task.id).duration + value["days"] > 3660:
                raise ProjectError("extension_duration_limit", 400)
            row = ExtensionRequest(
                task_id=task.id,
                assignment_id=assignment.id,
                request_id=value["request_id"],
                request_hash=fingerprint(value),
                assignee_id=actor.account_id,
                assignee_name=actor.display_name,
                days=value["days"],
                reason=value["reason"],
                created_at=self.now(),
            )
            project.version += 1
            session.add(row)
            session.flush()
            return {"extension_id": row.id, "version": row.version}

    def impact(self, session, project, row, directory, network=None):
        if network is None:
            nodes, config = self.scheduling.network(session, project, directory)
            source = self.scheduling.source_hash(session, project, nodes, config)
        else:
            original_nodes, config, source = network
            nodes = deepcopy(original_nodes)
        before = self.scheduling.calculate(config, nodes)
        target = next(n for n in nodes if n["id"] == row.task_id)
        if target["duration"] is None or target["duration"] + row.days > 3660:
            raise ProjectError("extension_duration_limit")
        target["duration"] += row.days
        after = self.scheduling.calculate(config, nodes)
        previous = {r["id"]: r for r in before["tasks"]}
        # Existing actual work is not silently moved by another task's extension.
        for node, result in zip(nodes, after["tasks"], strict=True):
            if node["status"] not in {"PENDING", "CANCELLED"} and (
                result["starts_at"] != previous[node["id"]]["starts_at"]
                or (
                    node["id"] != row.task_id and result["due_at"] != previous[node["id"]]["due_at"]
                )
            ):
                result["issue"] = "STARTED_PATH_REQUIRES_REPLAN"
                after["state"], after["forecast_at"] = "UNASSESSED", None
        return source, before, after, nodes

    def assess(self, authority, directory, value):
        if (
            set(value)
            != {
                "project_id",
                "extension_id",
                "project_version",
                "version",
                "reason",
                "affected_team",
                "confirm",
            }
            or value["confirm"] is not True
            or type(value["version"]) is not int
            or type(value["project_version"]) is not int
        ):
            raise ProjectError("invalid_extension", 400)
        reason, team = (
            content(value["reason"], 2000),
            content(value["affected_team"], 300),
        )
        with self.sessions() as session, session.begin():
            actor, project, leader, supervisor = self.scope(session, authority, value["project_id"])
            if not supervisor:
                raise ProjectError("extension_assessment_denied", 403)
            row, task = self.locate(session, project, value["extension_id"])
            if row.status != "PENDING":
                raise ProjectError("extension_not_actionable")
            if project.version != value["project_version"] or row.version != value["version"]:
                raise ProjectError("stale_extension")
            try:
                self.bound(session, project, row.id, directory)
                source, before, after, _ = self.impact(session, project, row, directory)
            except ProjectError as error:
                if not manages(actor, project) or error.code not in {
                    "extension_assignment_changed",
                    "task_assignee_ineligible",
                    "extension_not_actionable",
                }:
                    raise
                # A negative owner decision must remain possible after eligibility changes.
                # This snapshot cannot authorize approval or invent replacement dates.
                source = fingerprint(
                    {
                        "extension_id": row.id,
                        "project_version": project.version,
                        "task_version": task.version,
                        "resolution_issue": error.code,
                    }
                )
                before = after = {
                    "state": "UNASSESSED",
                    "forecast_at": None,
                    "tasks": [],
                    "overlaps": [],
                    "capacity_checked": False,
                    "resolution_issue": error.code,
                }
            state = session.get(DeliveryState, project.id)
            if not state:
                raise ProjectError("extension_schedule_required")
            delivery = record_assessment(
                session,
                project.id,
                state.schedule_version,
                project.version,
                after["state"],
                after["forecast_at"],
                "Proposed extension impact; no dates approved.",
                self.now(),
            )
            row.version += 1
            assessment = ExtensionAssessment(
                extension_id=row.id,
                delivery_assessment_id=delivery.id,
                actor_id=actor.account_id,
                actor_name=actor.display_name,
                project_version=project.version,
                task_version=task.version,
                extension_version=row.version,
                source_hash=source,
                before=encode(before),
                after=encode(after),
                reason=reason,
                affected_team=team,
                created_at=self.now(),
            )
            session.add(assessment)
            session.flush()
            escalation = session.scalar(
                select(OwnerEscalation).where(OwnerEscalation.source_request_id == row.id)
            )
            late = after["forecast_at"] and datetime.fromisoformat(
                after["forecast_at"]
            ) > self.owners.current_deadline(session, project)
            if late or after["state"] != "ASSESSED" or escalation:
                if escalation:
                    refresh_escalation(
                        session,
                        project.id,
                        escalation.id,
                        escalation.version,
                        delivery.id,
                    )
                else:
                    open_escalation(session, project.id, row.id, delivery.id, row.reason, team)
            return {"extension_id": row.id, "version": row.version}

    def current(self, session, project, row, task, assessment, directory, network=None):
        if not assessment or assessment.extension_id != row.id:
            return False
        _, current = self.owners.assessment(session, project, assessment.delivery_assessment_id)
        if (
            not current
            or assessment.project_version != project.version
            or assessment.task_version != task.version
            or assessment.extension_version != row.version
        ):
            return False
        source, _, after, _ = self.impact(session, project, row, directory, network)
        return source == assessment.source_hash and after == json.loads(assessment.after)

    def decide(self, authority, directory, value):
        required = {
            "project_id",
            "extension_id",
            "assessment_id",
            "project_version",
            "version",
            "request_id",
            "outcome",
            "reason",
            "self_confirm",
            "owner_preview_id",
            "confirm",
        }
        if (
            set(value) != required
            or value["confirm"] is not True
            or type(value["self_confirm"]) is not bool
            or type(value["version"]) is not int
            or type(value["project_version"]) is not int
            or value["outcome"]
            not in {
                "APPROVE",
                "REVISE_DEADLINE",
                "ACCEPT_FORECAST_LATE",
                "REQUEST_REPLAN",
            }
        ):
            raise ProjectError("invalid_extension", 400)
        value = {
            **value,
            "request_id": identifier(value["request_id"]),
            "reason": content(value["reason"], 2000),
        }
        with self.sessions() as session, session.begin():
            actor, project, leader, supervisor = self.scope(session, authority, value["project_id"])
            if not supervisor:
                raise ProjectError("extension_decision_denied", 403)
            replan = value["outcome"] == "REQUEST_REPLAN"
            if replan and not manages(actor, project):
                raise ProjectError("owner_deadline_decision_required", 403)
            row, task = (
                self.locate(session, project, value["extension_id"])
                if replan
                else self.bound(session, project, value["extension_id"], directory, False)
            )
            assessment = session.get(ExtensionAssessment, identifier(value["assessment_id"]))
            if not assessment or assessment.extension_id != row.id:
                raise ProjectError("extension_assessment_required")
            fallback, owner_decision = None, None
            prior = session.scalar(
                select(ExtensionDecision).where(ExtensionDecision.request_id == value["request_id"])
            )
            if value["outcome"] == "APPROVE" and not leader:
                if prior:
                    record = (
                        session.get(ReviewFallback, prior.fallback_id)
                        if prior.fallback_id
                        else None
                    )
                    if (
                        not record
                        or record.project_id != project.id
                        or record.scope not in {"EXTENSIONS", "BOTH"}
                        or not self.fallbacks.active(session, record)
                    ):
                        raise ProjectError("explicit_fallback_required", 403)
                    fallback = {"record_id": record.id}
                else:
                    fallback = self.fallbacks.require_in_transaction(
                        session,
                        authority,
                        project.id,
                        "EXTENSIONS",
                        assessment.delivery_assessment_id,
                    )
            if value["outcome"] != "APPROVE" and not manages(actor, project):
                raise ProjectError("owner_deadline_decision_required", 403)
            own = actor.account_id == row.assignee_id and value["outcome"] == "APPROVE"
            if value["self_confirm"] != own:
                raise ProjectError(
                    "explicit_self_extension_required" if own else "invalid_extension",
                    400,
                )
            if prior:
                if (
                    prior.extension_id != row.id
                    or prior.actor_id != actor.account_id
                    or prior.request_hash != fingerprint(value)
                ):
                    raise ProjectError("extension_request_conflict")
                return {"extension_id": row.id, "version": row.version}
            if (
                row.status != "PENDING"
                or (not replan and task.status not in {"PENDING", "IN_PROGRESS"})
                or project.version != value["project_version"]
                or row.version != value["version"]
            ):
                raise ProjectError("stale_extension")
            current = not replan and self.current(
                session, project, row, task, assessment, directory
            )
            after = json.loads(assessment.after)
            known = current and after["state"] == "ASSESSED" and after["forecast_at"] is not None
            if value["outcome"] != "REQUEST_REPLAN" and not known:
                raise ProjectError("extension_assessment_required")
            if value["outcome"] == "APPROVE":
                if value["owner_preview_id"] is not None:
                    raise ProjectError("invalid_extension", 400)
                if datetime.fromisoformat(after["forecast_at"]) > self.owners.current_deadline(
                    session, project
                ):
                    raise ProjectError("owner_deadline_decision_required")
            else:
                escalation = session.scalar(
                    select(OwnerEscalation).where(OwnerEscalation.source_request_id == row.id)
                )
                if not escalation or escalation.assessment_id != assessment.delivery_assessment_id:
                    raise ProjectError("extension_escalation_required")
                owner_decision = self.owners.decide_in_transaction(
                    session,
                    authority,
                    {
                        "project_id": project.id,
                        "escalation_id": escalation.id,
                        "request_id": value["request_id"],
                        "version": escalation.version,
                        "project_version": project.version,
                        "outcome": value["outcome"],
                        "reason": value["reason"],
                        "affected_team": assessment.affected_team,
                        "preview_id": value["owner_preview_id"],
                        "confirm": True,
                    },
                )
            change = None
            if value["outcome"] != "REQUEST_REPLAN":
                change = self.apply_schedule(
                    session, project, row, assessment, actor, value, directory
                )
            else:
                project.version += 1
            row.status = "REPLAN_REQUESTED" if value["outcome"] == "REQUEST_REPLAN" else "APPROVED"
            row.closed_at, row.version = self.now(), row.version + 1
            escalation = session.scalar(
                select(OwnerEscalation).where(OwnerEscalation.source_request_id == row.id)
            )
            if escalation and escalation.status == "PENDING":
                escalation.status, escalation.version = (
                    "DECIDED",
                    escalation.version + 1,
                )
            session.add(
                ExtensionDecision(
                    extension_id=row.id,
                    assessment_id=assessment.id,
                    request_id=value["request_id"],
                    request_hash=fingerprint(value),
                    actor_id=actor.account_id,
                    actor_name=actor.display_name,
                    outcome=value["outcome"],
                    reason=value["reason"],
                    self_approval=own,
                    fallback_id=fallback["record_id"] if fallback else None,
                    owner_decision_id=owner_decision["id"] if owner_decision else None,
                    schedule_change_id=change.id if change else None,
                    project_version=project.version,
                    created_at=self.now(),
                )
            )
            session.flush()
            return {"extension_id": row.id, "version": row.version}

    def apply_schedule(self, session, project, row, assessment, actor, value, directory):
        # Owner decision and task revision share one transaction.
        # Flush before acquiring the producer fence.
        session.flush()
        _, before, after, nodes = self.impact(session, project, row, directory)
        state = session.get(DeliveryState, project.id)
        generation = advance_schedule(session, project.id, state.schedule_version)
        preview = SchedulePreview(
            project_id=project.id,
            actor_id=actor.account_id,
            project_version=project.version,
            source_hash=assessment.source_hash,
            payload=encode({"extension_id": row.id}),
            result=encode(after),
            created_at=self.now(),
            valid_until=self.now(),
        )
        session.add(preview)
        for node, result in zip(nodes, after["tasks"], strict=True):
            plan = session.get(TaskSchedule, node["id"])
            if plan and (plan.current != encode(result) or node["id"] == row.task_id):
                plan.current, plan.duration = encode(result), node["duration"]
                session.get(WorkTask, node["id"]).version += 1
        project.version += 1
        session.flush()
        change = ScheduleChange(
            project_id=project.id,
            preview_id=preview.id,
            request_id=value["request_id"],
            request_hash=fingerprint(value),
            actor_id=actor.account_id,
            actor_name=actor.display_name,
            reason=value["reason"],
            before=encode(before),
            after=encode(after),
            schedule_version=generation,
            project_version=project.version,
            created_at=self.now(),
        )
        session.add(change)
        session.flush()
        record_assessment(
            session,
            project.id,
            generation,
            project.version,
            after["state"],
            after["forecast_at"],
            "Approved extension schedule; capacity is not guaranteed.",
            self.now(),
        )
        return change

    def workspace(self, authority, directory, project_id, page=0):
        if type(page) is not int or not 0 <= page <= 10000:
            raise ProjectError("invalid_page", 400)
        with self.sessions() as session:
            actor, project, leader, supervisor = self.tasks.scope(session, authority, project_id)
            query = (
                select(ExtensionRequest)
                .join(WorkTask, WorkTask.id == ExtensionRequest.task_id)
                .where(WorkTask.project_id == project.id)
            )
            if not supervisor:
                query = query.where(ExtensionRequest.assignee_id == actor.account_id)
            requests = session.scalars(
                query.order_by(ExtensionRequest.created_at.desc(), ExtensionRequest.id)
                .offset(page * 25)
                .limit(26)
            ).all()
            rows = []
            network = None
            for row in requests[:25]:
                task = session.get(WorkTask, row.task_id)
                assignment = self.tasks.assignment(session, task)
                if not supervisor and (not assignment or assignment.id != row.assignment_id):
                    continue
                a = session.scalar(
                    select(ExtensionAssessment)
                    .where(ExtensionAssessment.extension_id == row.id)
                    .order_by(ExtensionAssessment.extension_version.desc())
                    .limit(1)
                )
                d = session.scalar(
                    select(ExtensionDecision).where(ExtensionDecision.extension_id == row.id)
                )
                escalation = session.scalar(
                    select(OwnerEscalation).where(OwnerEscalation.source_request_id == row.id)
                )
                current = False
                if a and row.status == "PENDING":
                    try:
                        self.bound(session, project, row.id, directory)
                        if network is None:
                            nodes, config = self.scheduling.network(session, project, directory)
                            network = (
                                nodes,
                                config,
                                self.scheduling.source_hash(session, project, nodes, config),
                            )
                        current = self.current(session, project, row, task, a, directory, network)
                    except ProjectError:
                        current = False
                after = json.loads(a.after) if a else None
                rows.append(
                    {
                        "id": row.id,
                        "task_id": task.id,
                        "title": task.title,
                        "assignee_name": row.assignee_name,
                        "own": row.assignee_id == actor.account_id,
                        "days": row.days,
                        "reason": row.reason,
                        "status": row.status,
                        "version": row.version,
                        "created_at": utc(row.created_at),
                        "assessment_id": a.id if a else None,
                        "assessment_state": after["state"]
                        if current
                        else "STALE"
                        if a
                        else "UNASSESSED",
                        "forecast_at": after["forecast_at"] if current and supervisor else None,
                        "impact": encode({"before": json.loads(a.before), "after": after})
                        if a and supervisor
                        else None,
                        "follow_up": a.reason
                        if a
                        else "Assessment required; request remains pending.",
                        "escalation_id": escalation.id if escalation else None,
                        "escalation_version": escalation.version if escalation else None,
                        "decision_outcome": d.outcome if d else None,
                        "decision_reason": d.reason if d else None,
                        "decision_actor": d.actor_name if d else None,
                        "self_approval": d.self_approval if d else False,
                        "fallback_id": d.fallback_id if d else None,
                        "decided_at": utc(d.created_at) if d else None,
                    }
                )
            return {
                "project": project_view(project),
                "is_leader": leader,
                "can_assess": supervisor,
                "is_owner": manages(actor, project),
                "current_deadline": self.owners.current_deadline(session, project).isoformat(),
                "has_more": len(requests) > 25,
                "requests": rows,
            }
