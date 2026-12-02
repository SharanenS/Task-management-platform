# S17 employee extensions and coordination verification

Status: **local implementation and acceptance complete - READY FOR MANUAL REVIEW/STAGING**.
Finalized: 2 December 2026. Baseline: f56aa79, branch s17-extensions-coordination.
Initial worktree/index were clean. Formal closure still requires owner website
review and remote S17 CI after the owner's manual commit/push. S18 has not started.
The authoritative portal plan and Enterprise Task Platform chat were consulted;
the original document remains unchanged.

## Delivered scope

See s17-interactions-contract.md. Employees request whole working-day extensions
from their current assignment and track pending assessments and decisions through
the existing S14 domain. Requests do not stop progress, approve dates or erase
original overdue history. Ordinary employees receive no approval controls.

Current named coordination recipients acknowledge separately, then submit a
structured update, meeting acceptance or a future alternative-time proposal.
Acknowledgement alone does not satisfy the response. Responses are immutable per
recipient/action, identity comes from current authority, and reads/replay recheck
role, active membership and issuer. Peers cannot read other recipients/responses.
Only the current owner/ADMIN sees the management response history. Proposed times
and late responses never overwrite original required times.

Typed GraphQL input, exact-origin session writes, actor-bound retry identity and
no-store reads remain enforced. UI displays readable fields, not raw response
payloads. No browser bearer storage or private persistent client cache is added.

Migration 0010_coordination_responses adds one table with restrictive recipient
foreign keys, unique recipient/action and request IDs, and retained-history
protection on downgrade. Historical schema readers tolerate pre-S17 response-table
absence; live S17 readiness still requires the table. Cleanup verifies the exact
recipient/project ownership before deleting owned response children and parents.

The new private notifications service delivers minimal authorized activity from
persistent project-work facts, rechecking current authority on every read. It has
no public port, separate database, queue, email, automatic reminder or read-receipt
claim. The owner chose in-portal notifications only. Gmail activation/reset settings
are unchanged. Contextual leader queue notifications link to their authorized
project extension queue. Response notifications use the saved response time;
manager cards describe elapsed/upcoming required time separately from response state.

## Source and build evidence

| Check | Actual result |
| --- | --- |
| Full backend regression run before the final two display refinements | 470 passed, zero skips |
| Final focused S17 source, including response timestamp/privacy regression | 19 passed, zero skips |
| Affected historical migration/coordination rerun | 19 passed, zero skips; overlaps the regression scope |
| Typed recipient/notification API rerun | 10 passed, zero skips; overlaps source scope |
| Structure and fail-closed omission guards | 41 passed, zero skips |
| Web unit tests | 25 passed, zero skips |
| Web lint/typecheck/formatting | Passed, including the closing rerun |
| Python lint/formatting | Passed |
| Executable/committed schema and code generation | Passed |
| Browser inline operation validation | 15 operations validated, zero schema errors; not runtime acceptance |
| Production builds | Initial four-service build and final project-work/web display build passed |
| Notification production dependency audit | 20 packages, zero findings |
| Final deliverable review | 55 paths; no credential/private-artifact/invalid-character findings; whitespace check passed |
| Runtime/source parity | Project-work/gateway/notifications byte hashes match; final web journey passed |

Counts overlap and must not be added. The final focused suite covers the small
response timestamp correction made after the full 470-case run. Its source CI gate
requires at least 19 cases and rejects failures/errors/skips. No dependency version,
authentication rule, timeout or retry limit was weakened.

The first full backend attempt had 466 passes and two historical migration failures:
the coordination reader queried the future table on intentionally old schemas.
Batched optional historical response loading corrected that case, while live
readiness remains strict. A notification test's upstream-failure mock initially
also patched its test client; narrowing the mock corrected the test. Restricted
local test-server attempts were stopped and are not counted as passes.

## Credentialed acceptance

The repository-root credential-safe wrapper runs Playwright from apps/web with
one worker and zero retries. Each completed scope passed strict ownership/session
cleanup and an independent complete preservation comparison before proceeding.

| Scope | Actual result |
| --- | --- |
| S17 desktop | 6/6 passed, zero skips; repeated on final images |
| S17 tablet | 6/6 passed, zero skips |
| S17 mobile | 6/6 passed, zero skips |
| Retained desktop S14 extensions | 7/7 passed, zero skips |
| Retained desktop S10 owner decisions | 5/5 passed, zero skips |
| Retained desktop S9 manager coordination | 4/4 passed, zero skips |

Total: 18 responsive S17 cases and 16 retained cases across separate focused runs.
This is not a claim that one combined 60-case lifecycle passed locally. The final
desktop rerun additionally proves the accurate manager status wording and equality
of the response-notification timestamp to the persisted recipient response time.

The journeys cover employee request/pending continuity, independent leader approval,
decision delivery, separate acknowledgement, private structured response and current
manager read, meeting alternatives without rescheduling, exact-origin denial and
immediate membership revocation. Retained cases cover self-approval audit, owner
fallback scope/revocation, beyond-deadline owner decisions, unknown pending impact,
reassignment resolution, original schedules/deadlines and coordination follow-ups.

The PostgreSQL probe passed metadata parity, competing follow-ups and recipient
responses, one winner/one conflict, exact replay, immutable required time and verified
synthetic-issuer cleanup. Browser cleanup checks zero response children before
removing owned recipients. Full CI now requires 60 cases, 12 exact receipts, 11
domain cleanup proofs and seven third-employee proofs across the existing four
lanes. The capture-only email guard and existing limits remain unchanged. Full local
email lifecycle and intentional recovery outages were not run against Gmail.

## Failed attempts retained and diagnosed

| Attempt | First failing boundary and resolution |
| --- | --- |
| 4faeb477-7487-4610-80b9-da73f87945f9 | Desktop 0/6, five skips. Setup-operator token request timed out at the existing five-second limit before any identity creation. Receipt blocked, not clean. Independent preservation proved zero owned data/identities. Exact-origin non-credentialed discovery returned 200 in 496 ms before a fresh attempt. |
| 11128230-c53b-41fe-a424-1a45dca83df4 | Desktop 1/6, four skips. Employee decision feedback was not found after submit. The test navigated without first verifying command completion; added successful command status and persisted leader feedback before employee navigation. Cleanup/preservation passed. |
| 01d2740f-9532-436e-b036-0ac3dd14be20 | Desktop 1/6, four skips. Added response-body inspection collided with the form's reload. Removed body re-reading; successful status and saved feedback remain required. Cleanup/preservation passed. |
| cebef8f3-cef8-40ff-9ebf-aa33855224ef | Desktop 0/6, five skips. Same pre-identity setup-token boundary. Blocked receipt; independent baseline proved no owned data and original preservation. No provider restart, configuration change or timeout increase was used. |
| ac92a82d-a762-4f29-b6c3-95db3bd56d25 | Tablet 4/6, one skip. Saved meeting reason not found; the test had not waited for command completion. Added positive exact-origin command-status synchronization to coordination writes while retaining persisted UI assertions and original limits. Subsequent tablet/mobile scopes passed. Cleanup/preservation passed. |

All failed aggregates and sanitized original-stage diagnostics remain under ignored
test-results/reports/s17. Failed, skipped and discovery attempts count as no pass.
No screenshot, raw browser state, credentials, OIDC URL or query parameters are
included in diagnostics. Setup timeouts were not assigned an invented root cause:
Keycloak reported no log errors/warnings; a separate same-limit grant probe returned
200 in 826 ms and immediately revoked its own grant. No identity rebuild was justified.

Unrelated deploy Kafka briefly failed a health check during verification. The gate
stopped; no successful preservation/acceptance claim was made at that point. It
recovered without intervention before the next run. No unrelated service was
restarted/rebuilt or asserted to cause an application failure.

## Final cleanup and preservation

The immutable fresh baseline covers original people, calendar/work/history rows,
five realm identities/credentials/SMTP, primary ADMIN, all 45 original service
resources, mounts, unaffected IDs, previous stopped states and the Git index.
The sole resource addition is private notifications: 46 resources now. Successful
scopes and final checks matched the baseline, with no owned test data or health
exceptions. Only the approved project-work/gateway/web services were recreated;
the final display refinement updated project-work/web alone. No legacy resource,
volume, primary credential, Gmail setting or .env file was changed.

After every test finished, the owner-approved exact master-realm portal-bootstrap
account sign-out returned 204. Verification found zero historical setup sessions,
preserved the separate application ADMIN's exact session-ID digest, excluded its
own verification session by exact ID and revoked that grant (204). The setup
principal/credentials were preserved; no application ADMIN sign-out occurred.
See setup-account-signout.json, operator-sessions.json and preservation-final.json
under the ignored S17 report directory. Unreceived grants are not silently treated
as ordinary scoped cleanup; their uncertain sessions were resolved by explicit approval.

Local verdict: **READY FOR MANUAL REVIEW/STAGING**. Owner website review and remote
CI remain before formal closure. No Git staging/history/remote mutation or S18 work
was performed. The index remains unchanged and empty; all deliverables are unstaged.

Original plan SHA-256:
08af1dd1024824bbc91d7f0433e2e35e45db8b3e7084c9650edb99314199d6fd.


## PR42 CI integration correction - 2 December 2026

CI run 46823506316 (#51), commit 0dfed8a58b31c19485edcd1fefd4467630298562,
had two root failures and two dependent gate failures:

- Portal Structure and Build: the complete script-format command found one extra
  blank line in scripts/check_structure.py. Removed it using the configured formatter.
- Desktop lifecycle: all preceding work-domain PostgreSQL probes passed, then
  verify-account-entry-postgres.py rejected the known notifications service as
  unexpected. Its full-stack preflight now explicitly accepts notifications along
  with project-work/project-work-db. The base unexpected-service/port checks remain
  unchanged. The desktop browser suite never started in that CI lane.
- Authentication Lifecycle and Recovery and the quality gate correctly propagated
  those failures; their fail-closed behavior is unchanged.

The same CI run passed tablet 60/60, mobile 60/60, recovery 2/2 and the post-recovery
full desktop lifecycle 60/60, all with zero skips and verified scoped cleanup/health.
The successful lanes are evidence for that exact commit, not a claim that the failed
main desktop lane passed. Other application checks also passed. No passed browser
suite was repeated locally for this script-only correction.

Actual local verification of the correction:

| Check | Result |
| --- | --- |
| Exact CI Ruff check for scripts and tests/structure | Passed |
| Exact CI Ruff format check for scripts and tests/structure | Passed; 42 files formatted |
| New preflight guard regressions | 3 passed: known notifications accepted, unknown owned service rejected, unrelated project ignored |
| Complete account source suite including those regressions | 141 passed, zero skips |
| Structure suite | 41 passed, zero skips |
| Exact previously failing account PostgreSQL verifier | Passed schema constraints/scoped rollback, competing account/last-admin safeguards, reporting-cycle/role checks and exact cleanup |
| Fresh preservation baseline comparison | Passed all original rows, primary ADMIN, identities/credentials/SMTP, mounts/unaffected IDs, previous states and index; 46 resources, no health exceptions |

Only scripts/check_structure.py, scripts/verify-account-entry-postgres.py, the new
tests/account_entry/test_verification_preflight.py and this record are changed.
No application/authorization logic, CI gate, timeout, retry, environment, migration,
service or dependency version was changed. No service rebuild or outage was used.
The correction remains unstaged; the owner must commit/push it and obtain a fresh
successful remote CI run before merging PR42. No Git/GitHub mutation was performed.
