"""Employment reporting deliberately excludes account and private work fields."""

from collections import Counter
from datetime import UTC, datetime

from sqlalchemy import select
from taskspace_security.report_access import permission_fingerprint

from .access import AccessDenied, resolve_actor
from .management import ManagementError, management_session
from .models import Department, EmployeeProfile


class EmploymentReporting:
    def __init__(self, sessions):
        self.sessions = sessions

    def snapshot(self, identity):
        with management_session(self.sessions, identity, allowed_roles={"HR", "ADMIN"}) as (
            s,
            actor,
        ):
            people = s.scalars(
                select(EmployeeProfile)
                .where(EmployeeProfile.issuer == identity.issuer)
                .order_by(EmployeeProfile.display_name, EmployeeProfile.id)
                .limit(5001)
            ).all()
            if len(people) > 5000:
                raise ManagementError("report_too_large", 413)
            departments = dict(
                s.execute(
                    select(Department.id, Department.name).where(
                        Department.issuer == identity.issuer
                    )
                ).all()
            )
            counts = Counter(
                departments.get(p.department_id, "Not assigned") for p in people if p.active
            )
            active = sum(p.active for p in people)
            if resolve_actor(s, identity) != actor:
                raise AccessDenied()
            return {
                "title": "Employment report",
                "scope": "EMPLOYMENT",
                "generated_at": datetime.now(UTC).isoformat(),
                "guard": permission_fingerprint(
                    [identity.issuer, actor.account_id, actor.company_roles]
                ),
                "metrics": [
                    {"label": "Directory records", "value": len(people)},
                    {"label": "Active employees", "value": active},
                    {"label": "Inactive employees", "value": len(people) - active},
                ],
                "distribution": [
                    {"label": name, "value": count} for name, count in sorted(counts.items())
                ],
                "trend": [],
                "columns": ["Employee", "Department", "Employment status"],
                "rows": [
                    {
                        "key": p.id,
                        "cells": [
                            p.display_name,
                            departments.get(p.department_id, "Not assigned"),
                            "ACTIVE" if p.active else "INACTIVE",
                        ],
                    }
                    for p in people
                ],
                "note": (
                    "Basic directory records, including records created before a login account. "
                    "Department counts include active employees only. "
                    "No application roles are implied."
                ),
            }
