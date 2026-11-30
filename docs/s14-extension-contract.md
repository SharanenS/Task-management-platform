# S14 extension assessment and decisions

This supplements the unchanged original plan and the confirmed S10 choices.
A request remains pending until assessment and decision finish, not until task
completion. Project-work owns all extension truth in its existing database.
No new service, dependency, message queue or public port is added.

## Request and privacy

Only the current active EMPLOYEE assignee can request additional whole working
days for a scheduled PENDING or IN_PROGRESS task. The request binds the exact
assignment, reason and requested additional days. A task has at most one open
request. The request changes neither approved task dates nor original commitments,
and it does not prevent the assignee reporting progress. Awaiting-review,
completed and cancelled tasks cannot be extended through this workflow.

S14 exposes the contextual leader's own request form and the supervisor queue.
Other assignees use the same authenticated API contract; the employee-facing
request experience remains S17. No employee shell is represented as implemented.
Contributors see only their own current-assignment request discussions and
outcomes. They receive no peer impact snapshot or project-wide candidate forecast.
Current leader, current project owner and ADMIN inspect the scoped queue. HR,
unrelated managers, peers, removed members and inactive identities gain no rights.

## Impact and follow-up

Assessments use the complete bounded dependency network, pinned calendar, current
approved durations, eligibility and S12/S13 readiness/actual-completion safeguards.
Additional days extend the task's currently approved duration; they never reset
its requested or actual start. Independent paths remain parallel; capacity is not
guaranteed. Proposals show before/after task finishes and a nullable forecast.
Proposed impact never becomes the approved project forecast just by being assessed.
Assessment reasons and recorded team context are retained, without automatic blame.

Missing plans, ineligible assignees, unresolved past finishes, late completion
requiring reassessment, or changes moving another already-started task keep impact
UNASSESSED. Assessment failure leaves the request pending. No date is invented;
no unknown impact authorizes approval. A request for a revised plan closes the
extension decision workflow without completing the task or changing its schedule.
Unsupported actual-aware replanning is explicitly pending, not a guessed forecast.

A fresh assessment binds request/task/project versions, delivery generation,
calendar, eligibility, source network and calculated result. Ten-minute validity
and recalculation at decision also reject elapsed cutoffs. New progress,
reassignment, membership/role changes or a concurrent approved revision invalidate
old assumptions. Reassessment retains previous proposals and follow-up reasons.

## Decisions and audit

The current leader approves only when the recalculated forecast is known and
within the current approved project deadline. Leader self-extension requires
separate explicit self-confirmation and is audited as self-approval. Owner/ADMIN
within-deadline fallback additionally requires the current explicit EXTENSIONS or
BOTH absence record. REVIEWS-only scope and signing out grant no extension right.
The exact fallback record is retained and rechecked on replay.

Unknown or beyond-deadline impact opens/refreshes an S10 source-bound escalation.
Only current owner or ADMIN may REVISE_DEADLINE, ACCEPT_FORECAST_LATE or
REQUEST_REPLAN. Revision uses the existing actor-bound working-day deadline
preview. Owner decision, extension decision and schedule application share one
transaction; a task-write failure rolls back the owner decision too. The old
standalone owner mutation rejects linked extension decisions, preventing half an
approval. An escalation that becomes within-deadline can use the normal leader
path after reassessment.

Approval updates affected current schedules and working-day durations, retains
TaskSchedule.original and project original approval, advances delivery generation,
and creates a ScheduleChange with before/after snapshots. Original overdue history
and actual execution/review times remain intact. Forecast-late acceptance does not
claim delivered-late or mark any task completed.

Company transaction fencing, current post-lock authority, expected versions,
unique decision/request IDs and actor/payload hashes protect retries and concurrent
approvals. Exact replay never creates another schedule or decision. A changed
payload conflicts. Current authority/assignment/fallback is still checked before
returning a prior receipt.

## Storage, UI and verification

Migration 0009_task_extensions adds task_extension_requests,
task_extension_assessments and task_extension_decisions. It refuses downgrade
while extension evidence remains. Historical owner-schema tests continue to work
without future extension tables; current service readiness requires the new schema.
Private service routes require both verified bearer identity and trusted service
credentials. Typed GraphQL remains the business API; browser forms use the exact
configured origin and server-side session boundary, never browser bearer storage.
The UI includes empty/error/stale/unknown states, explicit confirmation, responsive
forms, bounded pages, timezone-formatted dates and decision provenance.

Source tests, the PostgreSQL competing-approval probe and seven focused
journeys cover self-extension, contributor approvals/staleness, owner escalation,
unknown pending continuity and privacy/revocation. Cleanup verifies exact project,
actor, assignment, assessment, schedule, owner-decision and fallback ownership,
then removes children before parents. No live mutation is authorized by a source
test or discovery run. See s14-verification.md for actual evidence and live gates.


## Changed assignment or eligibility

A request never transfers approval to a new assignee. The current owner/ADMIN may
record an unassessed resolution when the original assignment/eligibility is no
longer valid or the task can no longer be extended. Only REQUEST_REPLAN can close
that historical request; this negative decision does not revise schedules,
progress or completion. It retains the actor, reason, assessment and owner audit.
Current leaders/contributors cannot use this path. After explicit owner resolution,
the new eligible assignee may create their own distinct request. Positive approvals
retain every current-assignment, eligibility, assessment and fallback requirement.
