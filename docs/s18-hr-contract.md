# S18 HR employment contract

The approved HR policy permits company-wide basic employment records: display name,
department, job title and reporting manager. HR can create directory records before
accounts exist. A job title or reporting relationship grants no company or project role.

## Authority and privacy

The current account and employee profile must be active and carry exactly the HR
company role for every HR read, write and replay. Authentication remains server-side;
the browser receives no API bearer token. Role revocation applies to an existing session.
ADMIN retains account linking, role grants, activation/reset and account access changes.
The existing ADMIN organization API remains ADMIN-only. HR receives no project access.

The distinct HR GraphQL and internal API projections omit account IDs, identity
subjects, emails, role grants, provisioning details, credentials and sensitive personal
fields. The directory active flag is read-only. Employee lifecycle changes belong to
S19; HR cannot activate/deactivate employees in this stage. Unit archival is allowed
only when the shared organization rules find no active employee references.

## Shared domain and integrity

HR uses the people service and its existing organization command transaction and
advisory lock. It does not duplicate employment tables or run a migration. Shared
issuer scoping, optimistic versions, request ownership/idempotency, active reference
checks and reporting-cycle validation remain in force. Confirmation is required for
every HR command, including direct GraphQL and internal commands. Account linking is
rejected both by the HR facade and by the shared HR command instance under the lock.

Directory, reporting choices and units are bounded to 25 records per page. Name search
is literal and scoped before pagination. Current off-page selections stay visible on
edit forms. History returns only basic employment changes, filtered before its bounded
latest-25 projection; account-link activity and raw audit snapshots are excluded.

## Runtime and verification

Only people, gateway and web need updating. No new service, dependency or database
schema is introduced. Four serial browser cases per desktop/tablet/mobile verify
confirmed creation, editing/replay/version protection, authority/privacy and immediate
revocation. Cleanup checks audit ownership, marked names, issuer, associations and
outside references before deleting any test directory rows. Existing accounts,
ADMIN credentials, SMTP settings and unrelated domain data must remain intact.

S19 employment lifecycle is outside this change.
