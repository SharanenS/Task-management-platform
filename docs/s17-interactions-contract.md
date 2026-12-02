# S17 employee extensions and coordination

This supplements the unchanged authoritative portal plan. The owner selected
in-portal notifications only. Activation/password-reset email is unchanged.

Employees request additional whole working days from their exact current task
assignment. The S14 domain continues to enforce versions, assessment, current
leader/owner decisions, absence fallback and actor-bound replay. Requesting never
changes approved dates or stops progress. Decisions and original overdue history
remain separate from completion. Ordinary employees receive no approval controls.

Current named coordination recipients may acknowledge separately and then provide
one immutable structured response: progress/blockers/next steps, meeting acceptance,
or a reasoned future alternative time. The explicit confirmation acknowledges the
request when needed. Acknowledgement alone does not satisfy the response. Response
identity comes from current verified authority, never an input account identifier.
Peers see neither other recipients nor their responses. Only the current owner or
ADMIN sees management response history. Removal and inactive identity checks apply
to reads and replay as well as initial writes. Exact retries retain one action;
changed payloads, stale versions and repeat responses conflict. The original required
time is never rewritten by a late reply, acknowledgement or alternative proposal.

Migration 0010 adds one response/action table with restrictive recipient foreign
keys, unique actor-recipient action and request identities, and a retained-history
downgrade guard. No previous table is replaced. Cleanup verifies recipient/project
ownership before deleting exact response children and then existing owned parents.

The separate private notifications service delivers stable, minimal activity
messages from authorized committed project-work facts. It verifies bearer and
service credentials, forwards current identity, uses fixed configured upstreams,
and does not cache access. Domain facts remain persistent in project-work; there
is no separate delivery ledger, queue, email, read receipt or automatic reminder.
Pagination continues the two source streams and never implies a global activity
count. A request/decision state produces a stable notification identifier on retry.

Business input is typed GraphQL; browser writes use exact-origin server sessions.
No bearer token, private response cache or raw OIDC URL is placed in the client
or diagnostics. Runtime migration and service updates require separate approval.
