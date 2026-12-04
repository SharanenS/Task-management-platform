# S19 employment lifecycle contract

The original development plan remains unchanged. Employment coordination belongs
to the people service; project ownership, assignments and handover counts belong
to project-work. Existing directory and account records are reused.

## Authority and privacy

Current active HR or ADMIN can open and maintain onboarding, transfer and
offboarding cases. HR can request provisioning/deactivation; only ADMIN can resolve
or decline the request. Resolution verifies the existing account operation outcome,
not a manually checked promise. Existing account management retains provider calls,
email actions, role grants, last-administrator protection and fail-closed access.
No lifecycle command creates a role grant or sends email.

Owner-approved handover policy: only the current owner or ADMIN can transfer a
project to an active MANAGER or ADMIN. The old owner immediately loses owner access;
original creator, deadlines, assignments, reviews and decisions are retained.
HR receives counts of owned projects, active task assignments, current project
appointments and direct reports, without project IDs, task details or account IDs.
Those details remain accessible only through existing authorized project screens.

## State and integrity

Each employee has at most one open case. Cases retain their reason, confirmed
transfer destination, version and append-only action history. Reads, writes and
replays resolve current authority; request IDs bind actor and exact intent.
Commands require confirmation, bounded notes and exact integer versions.

Onboarding completion requires an ADMIN-resolved account request and an active,
linked account/profile with one company role and no incomplete provisioning.
Transfers use the shared people lock, active unit checks and reporting-cycle rules;
completion rejects stale employee versions and does not alter account permissions.

Offboarding completion requires ADMIN resolution of access removal, an inactive
application account and a completed latest deactivation operation where an account
exists. Fresh project-work counts and active reporting relationships must all be
zero. Missing/invalid/unavailable responsibility data fails closed. Final completion
marks the employment record inactive while retaining identity and historical data.
An unlinked directory employee still needs ADMIN to resolve the no-account case.

People account operations and employment changes share the existing company lock.
Project handover and assignment changes share the existing project-work company
lock. Offboarding checks work after account access is disabled; project assignments
and transfers recheck current target eligibility inside their transaction. No
cross-service database writes or distributed transaction claims are introduced.

## Delivery boundaries

Two additive people tables and one project-work ownership-history table are planned.
Downgrade must refuse retained lifecycle/ownership history. No new service or
credential is introduced. Runtime migration/service updates require separate owner
approval. Tests must verify scoped cleanup and preservation of existing records,
ADMIN credentials, SMTP settings, unrelated services and the Git index.

S20 has not started. Local source verification, migration checks, PostgreSQL
concurrency, desktop/tablet/mobile acceptance and owner review are required before
handoff. No passing result is implied by this contract.
