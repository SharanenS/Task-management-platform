"""Authorized committed business facts for the notification delivery service.

No independent business decision or copied private response content is exposed.
"""

from .coordination import CoordinationService
from .extensions import ExtensionService
from .memberships import read_actor


class NotificationEvents:
    def __init__(self, sessions):
        self.coordination = CoordinationService(sessions)
        self.extensions = ExtensionService(sessions)

    def workspace(self, authority, directory, project_id, page=0):
        actor = read_actor(authority)
        employee = actor.role == "EMPLOYEE"
        coordination = (self.coordination.inbox if employee else self.coordination.workspace)(
            authority, project_id, page
        )
        extensions = self.extensions.workspace(authority, directory, project_id, page)
        events = []
        for row in coordination["records"]:
            if employee:
                own = row["recipients"][0]
                kind = (
                    "COORDINATION_REQUEST"
                    if own["response_state"] == "PENDING"
                    else "COORDINATION_RESPONDED"
                )
                events.append(
                    {
                        "id": row["id"],
                        "kind": kind,
                        "created_at": own["responded_at"] or row["created_at"],
                    }
                )
            else:
                for recipient in row["recipients"]:
                    if recipient["response_state"] == "RESPONDED":
                        events.append(
                            {
                                "id": row["id"] + ":" + recipient["account_id"],
                                "kind": "COORDINATION_RESPONSE",
                                "created_at": recipient["responded_at"],
                            }
                        )
        for row in extensions["requests"]:
            events.append(
                {
                    "id": row["id"],
                    "kind": "EXTENSION_DECISION"
                    if row["decision_outcome"]
                    else "EXTENSION_PENDING",
                    "created_at": row["decided_at"] or row["created_at"],
                    "team": employee and not row["own"],
                }
            )
        return {
            "events": events,
            "has_more": coordination["has_more"] or extensions["has_more"],
            "employee": employee,
        }
