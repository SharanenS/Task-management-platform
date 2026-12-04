"""Minimal active-account references for authorized project appointments."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .access import AccessDenied, resolve_actor
from .models import Account, CompanyRoleGrant, EmployeeProfile


class ProjectDirectory:
    def __init__(self, sessions):
        self.sessions = sessions

    def lookup(self, identity, account_id=None, page=0, search=""):
        with self.sessions() as s:
            actor = resolve_actor(s, identity)
            if actor.company_roles not in {("ADMIN",), ("MANAGER",)}:
                raise AccessDenied()
            if (
                type(page) is not int
                or not 0 <= page <= 10000
                or not isinstance(search, str)
                or len(search) > 100
            ):
                raise ValueError("Invalid page")
            query = (
                select(Account)
                .join(EmployeeProfile)
                .where(
                    Account.issuer == identity.issuer,
                    EmployeeProfile.issuer == identity.issuer,
                    Account.active.is_(True),
                    EmployeeProfile.active.is_(True),
                    select(func.count())
                    .select_from(CompanyRoleGrant)
                    .where(CompanyRoleGrant.account_id == Account.id)
                    .correlate(Account)
                    .scalar_subquery()
                    == 1,
                )
                .options(selectinload(Account.profile), selectinload(Account.grants))
            )
            if account_id is not None:
                query = query.where(Account.id == str(UUID(account_id)))
            else:
                query = query.where(
                    Account.grants.any(CompanyRoleGrant.role == "EMPLOYEE"),
                    func.lower(EmployeeProfile.display_name).contains(
                        search.lower(), autoescape=True
                    ),
                )
            rows = s.scalars(
                query.order_by(EmployeeProfile.display_name, Account.id).offset(page * 25).limit(26)
            ).all()
            values = [
                {
                    "account_id": r.id,
                    "display_name": r.profile.display_name,
                    "active": True,
                    "role": r.grants[0].role,
                }
                for r in rows
                if len(r.grants) == 1 and r.grants[0].role == "EMPLOYEE"
            ]
            if account_id is not None:
                return values[0] if values else {"account_id": account_id, "active": False}
            return {"candidates": values[:25], "has_more": len(values) > 25}

    def task_references(self, identity, account_ids):
        # Private exact-reference lookup; project-work must authorize membership first.
        if not isinstance(account_ids, list) or len(account_ids) > 25:
            raise ValueError("Invalid account references")
        ids = list(dict.fromkeys(str(UUID(v)) for v in account_ids))
        with self.sessions() as s:
            actor = resolve_actor(s, identity)
            if actor.company_roles not in {("ADMIN",), ("MANAGER",), ("EMPLOYEE",)}:
                raise AccessDenied()
            rows = s.scalars(
                select(Account)
                .join(EmployeeProfile)
                .where(
                    Account.id.in_(ids),
                    Account.issuer == identity.issuer,
                    EmployeeProfile.issuer == identity.issuer,
                    Account.active.is_(True),
                    EmployeeProfile.active.is_(True),
                    select(func.count())
                    .select_from(CompanyRoleGrant)
                    .where(CompanyRoleGrant.account_id == Account.id)
                    .correlate(Account)
                    .scalar_subquery()
                    == 1,
                    Account.grants.any(CompanyRoleGrant.role == "EMPLOYEE"),
                )
                .options(selectinload(Account.profile), selectinload(Account.grants))
                .order_by(Account.id)
            ).all()
            return [
                {
                    "account_id": r.id,
                    "display_name": r.profile.display_name,
                    "active": True,
                    "role": "EMPLOYEE",
                }
                for r in rows
            ]

    def owners(self, identity, account_id=None, page=0):
        if type(page) is not int or not 0 <= page <= 10000:
            raise ValueError("Invalid page")
        with self.sessions() as s:
            actor = resolve_actor(s, identity)
            if actor.company_roles not in {("ADMIN",), ("MANAGER",)}:
                raise AccessDenied()
            query = (
                select(Account)
                .join(EmployeeProfile)
                .where(
                    Account.issuer == identity.issuer,
                    EmployeeProfile.issuer == identity.issuer,
                    Account.active.is_(True),
                    EmployeeProfile.active.is_(True),
                    select(func.count())
                    .select_from(CompanyRoleGrant)
                    .where(CompanyRoleGrant.account_id == Account.id)
                    .correlate(Account)
                    .scalar_subquery()
                    == 1,
                    Account.grants.any(CompanyRoleGrant.role.in_(["ADMIN", "MANAGER"])),
                )
                .options(selectinload(Account.profile), selectinload(Account.grants))
            )
            if account_id is not None:
                query = query.where(Account.id == str(UUID(account_id)))
            rows = s.scalars(
                query.order_by(EmployeeProfile.display_name, Account.id).offset(page * 25).limit(26)
            ).all()
            values = [
                {
                    "account_id": r.id,
                    "display_name": r.profile.display_name,
                    "role": r.grants[0].role,
                    "active": True,
                }
                for r in rows
            ]
            if account_id is not None:
                return values[0] if values else {"account_id": account_id, "active": False}
            return {"candidates": values[:25], "has_more": len(values) > 25}
