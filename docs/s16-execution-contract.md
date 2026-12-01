# S16 employee execution and completion submission

This supplements the unchanged development plan. S16 uses the existing employee
shell, project-work execution/review domain, typed gateway and authenticated web
command route. It adds no service, dependency, table or migration.

Only the exact current assignee may start eligible work, report progress and
blockers, or submit completion. Existing account/role/membership eligibility,
dependency/date readiness, version fences, confirmation and actor/payload-bound
request replay remain authoritative at every command. Planned dates and original
commitments are never moved by execution. Reporting 100% is not completion.

Ordinary employees cannot approve their own submissions or act as another
assignee. Existing explicitly audited contextual leader self-approval remains
separate, accessible only through established project review authority; employee
execution forms expose no decision action. Existing scoped absence fallback and
review permissions are unchanged. Returned work resumes IN_PROGRESS with retained
feedback, may be updated and resubmitted, and reaches COMPLETED only after approval.

Personal task detail includes current versions/action availability plus the latest
25 own work updates and 25 submissions for the exact current assignment. Older
records remain stored and truncation is explicit. Feedback includes reviewer,
outcome and decision time; submission and approval times remain distinct. No opaque
submission snapshot is added to the personal API. Peer/prerequisite summaries
retain exactly reference, title, assignee display name and general status. Personal
history cannot be traversed through a colleague summary or guessed task route.

Forms keep the request identity on an uncertain response, require explicit
confirmation, send no bearer token to browser code, and refresh current server
state after success. Stale requests are rejected by existing domain rules.
Only minimal task/version state is passed to client forms. No private browser
storage/cache, email, extension flow or S17 implementation is introduced.

Source work and checks are authorized. Live updates require separate approval and
use the existing employee-workspace runtime helper for only project-work, gateway
and web, with no migration. Acceptance must verify employee-to-leader UI review,
return/resubmission, readiness, replay, stale/current authority and peer privacy.
Disposable ownership and all scoped cleanup proofs remain mandatory. Existing
ADMIN credentials, Gmail configuration, real work and legacy resources are kept.
