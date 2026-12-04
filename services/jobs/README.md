# Durable report exports

This service owns requester-bound CSV export requests, results, outbox records and
execution leases. It never accesses people or project-work databases. Source data
and authorization are resolved by those domains with a dedicated report credential.
User bearer/refresh tokens are never stored or published. Broker messages contain
only an opaque job UUID on the private `dailygo.reports.v1` queue/vhost.

The API, publisher and Celery worker run as separate processes from one image.
Requests and outbox rows commit together. Publication uses broker confirms;
recoverable claims and fenced writes make duplicate delivery safe. Interrupted
execution is recovered after its lease; source outages use at most five attempts.
CSV data expires after 24 hours and the publisher clears expired results. Unknown
dates/progress stay blank. Spreadsheet formula prefixes are neutralized before CSV
quoting. Both generation and download resolve current permissions; changed scopes
invalidate previously generated snapshots.

Apply the private initial migration and start the five report resources only with
owner approval through `scripts/reporting-development.py up --apply-migration`.
There are no public report-service, database or broker ports. Development secrets
live under ignored `.local/reporting`; `.env` and legacy queues remain untouched.
See `docs/s20-reporting-contract.md` and `docs/s20-verification.md` for scope and
actual verification. No automated reminder schedule or real-email delivery is added.
