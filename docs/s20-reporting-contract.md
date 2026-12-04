# S20 role reporting and refinement

The original development plan remains unchanged. The owner selected queued CSV
reports. S21 and legacy retirement are outside this stage.

## Scope and authority

Project-work owns work counts, task status distributions and confirmed schedule
timelines. ADMIN sees its authorized company work; MANAGER sees currently owned
projects; EMPLOYEE sees current personal assignments. An explicit project report
allows the current project leader to see its team, while an ordinary contributor
continues to see only personal private data. HR alone grants no work access.

People owns HR/ADMIN employment counts and department distributions. No account
IDs, login emails, credentials, role grants or private work data enter that report.
Reports never confer access or change business records. Unknown schedules and
progress remain absent; an unset progress value is not a claimed zero.

All aggregation, ordering, row limits, timelines and CSV cells use the same
authorized source projection. Unsupported filters are rejected; peer-private
values cannot affect a personal report. Counts describe actual committed records,
not fabricated productivity or capacity promises. Charts have text/table alternatives.

## Queued export ownership

The jobs service owns export requests, durable outbox publication, execution
leases, fencing and CSV results in its private database. A private RabbitMQ and
Celery worker execute report jobs. They use a queue/vhost distinct from the legacy
system. Business services retain data ownership; jobs cannot query their databases.

The requester identity is taken from a verified bearer, never client role/subject
headers. No user bearer or refresh token is retained in a job or broker message.
Dedicated internal report credentials let the worker ask authoritative services
to re-resolve that exact requester and return only its current allowed report.
Generation and download both recheck current account, role and resource access.
Downloads are requester-only. A permission fingerprint prevents a stored snapshot
from surviving reassignment, membership/leadership revocation or ownership changes.
CSV output escapes spreadsheet formulas. Results are bounded, expire, and have a
visible generation time; they are explicitly snapshots, not live commitments.

Atomic job/outbox creation and exact request replay avoid duplicate requests.
Publisher confirmation, recoverable leases and fenced writes prevent duplicate
delivery or a stale worker from publishing competing results. Service outages
retain pending work with bounded attempts and safe failure codes. No generic
arbitrary task executor, upstream URL or selectable database query is exposed.

## Notification refinement

Existing in-portal request/decision notifications remain current-access checked.
Report completion is shown from the requester's durable report status. No real
email, automated reminder interval or escalation policy is introduced by S20.
Reminder processing requires a separately agreed interval and escalation rule.

## Verification and operation

Source checks cover calculations, peer and HR privacy, export permissions,
formula escaping, exact replay, redelivery, lease recovery and stale-worker fencing.
Approved runtime checks must cover actual PostgreSQL/RabbitMQ/Celery execution,
responsive role journeys, revocation before generation/download, scoped cleanup
and preservation. Recovery tests require an owned isolated stack and explicit
approval. No local runtime update or new service is authorized by this document.
All Git history and remote operations remain with the owner.


The credential-safe root wrapper runs normal reporting with
`python scripts/run-s1-acceptance.py --project desktop --reports-only` (replace
only the viewport with tablet/mobile). Report recovery is a separate desktop-only
opt-in: `python scripts/run-s1-acceptance.py --project desktop --report-recovery-only`.
It sets `S20_REPORT_RECOVERY=1` for the four-case spec; direct execution without
that opt-in fails closed. Both paths use one worker and zero retries. Credentials
come from existing ignored local setup, never command-line arguments or `.env`
edits. All five report resources and current calendar services must be healthy.

After separate owner approval, recovery stops only the exact verified report
broker, publisher or worker, one at a time. CSV generation pauses; the report API,
source services and databases remain online. A per-case restoration hook and an
independent wrapper restoration pass restart exact recorded targets even after
failure, then require all 16 portal services healthy. No container, volume or
queue is removed. Tests verify and delete only run-owned identities, sessions,
accounts and report rows. The isolated CI recovery suite also executes this scope;
normal desktop/tablet/mobile suites never implicitly execute outages.
