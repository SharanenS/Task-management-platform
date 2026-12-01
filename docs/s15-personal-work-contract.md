# S15 employee workspace contract

This supplements the unchanged original development plan. S15 introduces the
employee shell, assigned projects, own task detail, working-day schedule/readiness
and permitted colleague summaries. Execution forms remain S16; employee extension
forms remain S17. Existing contextual leader controls are retained separately.

## Authority and projection

Only the current active EMPLOYEE company role enters /employee. Current account,
profile and role are checked on the server on every request. Project-work then
independently verifies the bearer and current people authority plus exact issuer
and current project membership. Company role alone never grants a project. The dedicated employeeProjects list
returns an empty result for an active employee with no appointments; generic
project readers and all project-detail checks retain their existing denial rules.

The personal API returns private task fields only for the exact current assignee,
even when that employee leads the project. Reassignment removes personal detail
immediately; the new assignee can read it. Membership removal or role change denies
the project, including direct queries and guessed task routes. Existing contextual
leader authorization remains separate and unchanged.

ColleagueTaskSummary is a separate GraphQL type containing exactly task reference,
title, assignee display name and general status. Prerequisites use this same public
type. It has no private relationships, dates, duration, progress, blockers,
assignment details, review notes or extension discussions. Personal fields are not
nullable peer fields that can accidentally become populated later.

Own ownership is selected before pagination; own and colleague pages are separate.
Ordering uses only public title and reference. No private search/filter/sort/count,
project forecast, overlap set or private JSON is exposed. All current project tasks
remain subject to the existing bounded schedule analysis. Readiness is computed
using the authoritative S12 dependency and S13 completion rules; it never authorizes
an execution mutation or guarantees employee capacity. Missing plans remain unknown.

## Interface and service ownership

Successful employee sign-in now opens /employee. /projects forwards the employee
to assigned projects; contextual project routes retain their authorization and use
the employee shell. Manager/admin routes and HR's pending entry remain separate.
The interface includes honest empty/search/error/404 states, separate paginated
lists, own original/current dates displayed in the pinned project timezone,
readiness and safe prerequisite summaries, responsive navigation and secure logout.
No illustrative metrics or fake tasks are added. Browser code receives no bearer
or persistent private work cache.

Project-work owns the read projection; gateway owns typed GraphQL; people remains
authority for current account/profile/role eligibility. No new table, migration,
service, dependency or port is needed. Runtime updates require separate approval
and touch only project-work, gateway and web. Existing data and credentials must be
preserved and only receipt-verified disposable fixtures may be deleted.
