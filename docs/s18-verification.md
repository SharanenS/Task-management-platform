# S18 HR shell and employee records verification

Status: **LOCAL ACCEPTANCE COMPLETE — READY FOR MANUAL REVIEW AND STAGING**.
Baseline: `ad93428`. Branch: `s18-hr-employee-records`.
The original development plan is unchanged. S19 has not started.
Owner website review and remote CI remain owner-controlled gates after local acceptance.

## Delivered scope

HR has a separate portal and company-wide basic employment directory: names,
departments, job titles and reporting managers. Directory records can precede login
accounts. Distinct HR API types omit emails, identity subjects, account IDs, grants,
provisioning details and sensitive fields. Current active HR authority is checked
for reads, writes and replays. ADMIN account authority and project permissions
remain separate. Existing people tables, command locking, optimistic versions,
issuer boundaries and reporting-cycle rules are retained. No migration, dependency
or service was added. See `s18-hr-contract.md`.

## Diagnosed failures and corrections

- Creating an employee could save successfully while navigation was canceled by an
  immediate refresh. Creation now navigates once; updates refresh in place. The
  corrected Linux web image was built and verified against the running image.
- S18 redirects HR accounts into `/hr`. The retained S2 case reloaded that protected
  route after deleting its account but expected the account-entry message. It now
  verifies protected-route denial, then explicitly visits `/auth/ready` and verifies
  the original account-entry denial. The direct GraphQL 403 assertion remains.
- S3 changes its disposable password. The non-email subset skips S4, which previously
  happened to restore that password before S5. S3 now restores only its verified
  disposable identity after proving old-password rejection, new-password acceptance,
  required password changes, repeat provisioning safety and role revocation. No
  primary administrator password is reset.
- Setup requests and native Windows browser workers also failed under resource
  pressure. Read-only measurements found Docker CPU pressure around 66%, Windows
  free RAM around 500 MiB and a worker exit code of 3221226505. Closing unused host
  applications and the approved temporary legacy pause provided a responsive Linux
  verification runtime. Resource pressure did not excuse later assertion failures:
  S2 and S5 were diagnosed and corrected separately before the affected rerun.

Provider setup uses a same-origin Playwright request client with the existing
five-second deadline, zero retries and no redirects. Unit coverage checks exact
origin rejection, abort handling, disposal and sanitized errors. Diagnostics expose
fixed failure categories and worker exit metadata without credentials, raw OIDC
URLs or query parameters. No authorization/cleanup assertion, request deadline,
45-second test limit or retry policy was relaxed.

## Passing checks

| Check | Actual final outcome |
| --- | --- |
| Full backend source suite | 512 passed, zero skips |
| Focused HR source runner | 38 passed, zero skips; subset of the 512 |
| Web unit tests | 31 passed, zero skips |
| Repository structure | 42 passed, zero skips; final HR omission/boundary regressions also passed |
| Web formatting, lint and types | Passed; focused lint/type checks rerun after final retained-test corrections, then formatting corrected |
| Python lint and formatting | Passed across 91 applicable files |
| GraphQL schema export and generated operations | Passed; generated types consistent |
| PostgreSQL integration | Schema/rollback; account concurrency and last ADMIN; reporting-cycle concurrency and scoped cleanup all passed |
| Normal Linux production web build | Passed on corrected application source, including types and routes |
| Frontend production dependency audit | Zero vulnerabilities |
| Gateway and people dependency lock audits | No known vulnerabilities |
| Desktop HR journey | 4/4 passed, zero skips |
| Tablet HR journey | 4/4 passed, zero skips |
| Linux mobile HR journey | 4/4 passed, zero skips; exact cleanup receipt verified |
| Retained non-email desktop authentication/organization | 8/8 passed, zero skips; exact cleanup receipt verified |

HR browser cases cover confirmed creation, editing/replay/version/reference
protection, privacy/authorization/cross-origin denial and immediate role revocation
without changing the session. Retained cases cover protected entry, invalid login,
valid login/cookie privacy/server expiry/logout, callback and origin tampering,
nonce mismatch, current account/role enforcement, administrator password/security
behaviour and company structure/account association. No real email was sent.

One existing FastAPI/httpx deprecation warning remains. Default Windows Turbopack
builds failed twice at CSS-worker startup. An earlier Windows webpack diagnostic
build passed; final deployment evidence is the normal Linux production build.
This Windows environment limitation remains recorded and was not suppressed.

## Report integrity and historical failures

Earlier setup timeouts, interrupted native mobile runs, dependent skips and the
retained 6/8 failure are preserved as failure history; none count as passes.
The provider transport probe is diagnostic evidence only.

The final retained-only temporary runner printed 8/8 passes but exited 1 while
saving its additional summary: that mode had not created the summary directory.
The original exported Playwright report has status passed, eight selected/passed,
zero skips and no runner failures. It was validated against the exact run log and
its single cleaned receipt, including all nine required cleanup flags. The passing
report was recovered without rerunning the journeys; the prior failing report was
retained separately. The temporary report helper now creates its output directory.
Its original nonzero wrapper exit remains documented rather than reported as a
successful wrapper run. Machine-readable validation is retained locally.

## Scoped cleanup, restoration and preservation

Interrupted runs were recovered only after exact receipt, identity attributes,
creation-window and outside-reference checks. One timed-out create request left a
single identity from run `ba2a2bc1-22eb-4d2a-8b26-f24c8268b446`; its exact username,
email, run marker and creation time were verified, absence of application records
was checked, then only that identity was deleted and its setup grant revoked.

Final preservation against the original baseline passed:

- Existing people and project-work rows unchanged; no owned test data remains.
- Realm identities, credential hashes and SMTP configuration unchanged; primary
  ADMIN preserved. Approved setup-account sign-out acknowledged successfully;
  zero setup sessions remain and primary ADMIN session rows are unchanged.
- Read-only Redis inspection found zero remaining application sessions for 24
  known owned subjects. All final acceptance cleanup receipts passed.
- All 46 recorded Compose resources retain their mounts and unaffected container
  IDs. All 26 previously running legacy containers were restarted in dependency
  order; originally healthy services are healthy. Final health exceptions: none.
- Temporary Linux browser containers were removed by exact run labels/IDs after
  diagnostics export. Their cached test image remains. No volumes were deleted.

The owner explicitly accepted two runtime exceptions: SwiftDrop Kafka remains
stopped after its OOM exit; legacy RabbitMQ keeps an explicit 12-CPU limit (all host
CPUs), rather than its original zero/unlimited metadata. Its temporary half-CPU
restriction was removed. Neither exception required container recreation.

## Owner handoff

The 44 changed deliverable files were reviewed, including untracked source. No
configured live credentials or generated test artifacts were found. No model,
migration, lockfile or legacy-source changes are included. Read-only Git checks
confirm the index matches the original baseline and remains empty of staged changes.
The plan and `.env` remain unchanged. No staging, commit, push, branch change or PR
operation was performed. Owner website review and remote CI are still required;
S19 is not started automatically.

Proposed commit message: `add S18 HR workspace and basic employment management`.
