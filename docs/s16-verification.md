# S16 execution verification

Status: **local implementation and acceptance complete - READY FOR MANUAL REVIEW/STAGING**.
Finalized: 2 December 2026. S16 closure still requires owner website review and
remote S16 CI after the owner's manual commit/push. S17 has not started.
Baseline: 40bbd36 (S15 PR40 merge), branch s16-employee-execution; initial index/worktree clean.
S15 PR-head CI run 46674085470 (#47) succeeded for
15a95c66f9153f6808dd16c11d521644bcb5fd64. This is PR-head evidence, not a
separate post-merge workflow claim. Original plan and Enterprise Task Platform
chat were consulted; the original plan remains unchanged.

## Delivered scope and authority

See s16-execution-contract.md. Employees can start eligible assigned work, record
progress/blockers, submit completion, read their own work updates and review
feedback, and resubmit returned work. Existing S13 commands and permissions are
reused through the existing gateway and authenticated web command route.

Only the exact current eligible assignee can execute. Current account/role,
project membership, versions, confirmation and actor/payload-bound replay remain
checked by the domain. Ordinary employees cannot approve their own work. Existing
explicit contextual leader self-approval and scoped fallback remain separate and
audited. Submission, approval, reported percentage and planned dates stay distinct.

Personal detail exposes at most 25 own updates and 25 current-assignment
submissions with explicit truncation indicators. No opaque submission snapshot
or private peer history is added. Peer/prerequisite summaries retain exactly
reference, title, assignee display name and general status. Forms receive only
minimal task/version state and retain request identity for an uncertain response.
No browser bearer/persistent private cache is introduced.

Only project-work, gateway and web were updated with approval. Two later markup
corrections rebuilt web alone. There is no new service/dependency/table/migration,
.env edit, real email, intentional outage, legacy modification or volume cleanup.
The existing 0009_task_extensions migration head is unchanged.

## Source and build evidence

| Check | Actual result |
| --- | --- |
| Full backend source suites | 451 passed, zero skips, including eight new S16 cases |
| Focused execution/personal/review source run | 70 passed, zero skips; a subset of the full backend scope |
| New S16 source CI entrypoint | 8/8 passed, zero skips; included in the backend scope |
| Structure and fail-closed CI guards | 40 passed, zero skips |
| Web unit tests | 25 passed, zero skips |
| Python CI lint/format | Passed |
| Final web lint/format/typecheck | Passed after the UI and retained-test corrections |
| Executable/committed schema and codegen | Passed |
| Browser operation validation | Nine valid inline operations; private peer-history probe rejected |
| Production build | Passed locally and in the final approved web image, including types |
| Runtime/source parity | Project-work/gateway hashes and web execution controls matched reviewed source |
| Deliverable review | 24 tracked/untracked files; no credentials/private artifacts/migration files included |

The new source CI entrypoint requires at least eight cases with zero failures,
errors or skips. CI adds four S16 browser cases to the full lifecycle: 54 cases,
11 exact cleanup receipts, ten domain proofs and six third-employee proofs. The
four independent lanes, one worker, zero retries and existing limits are retained.
The existing employee workspace runtime helper is reused, avoiding a duplicate
three-service build. Full local S4/email lifecycle was not run against Gmail;
its capture-only guard remains intact. Remote CI uses its isolated mailbox.

## Credentialed browser acceptance

The repository-root safe wrapper invokes Playwright from apps/web, one worker,
zero retries. Each completed scope below also passed strict cleanup and an
independent complete preservation comparison before the next scope.

| Scope | Actual result |
| --- | --- |
| Desktop S16 execution | 4/4 passed, zero skips |
| Tablet S16 execution | 4/4 passed, zero skips |
| Mobile S16 execution | 4/4 passed, zero skips |
| Retained desktop S15 workspace | 6/6 passed, zero skips |
| Retained desktop S13 review | 5/5 passed, zero skips |
| Retained desktop S12 scheduling | 4/4 passed, zero skips |

Total: 12 responsive execution cases and 15 retained cases passed across separate
focused runs. This is not a claim that one combined 54-case lifecycle passed locally.
Four execution cases prove start/progress/blocker resolution and 100% separation,
replay/stale request handling, ordinary self-review denial, leader return and
independent approval, retained resubmission feedback, dependency release without
moving dates, exact-origin rejection, peer privacy and immediate membership
revocation. The revoked task page must show the unavailable heading and omit
its actual private instructions. Structural validation/discovery is not a pass.

Successful aggregates and sanitized failed attempts are retained under ignored
test-results/reports/s16; exact identity ownership/cleanup receipts remain under
.local/auth/runs. Reproduction uses the root wrapper with --execution-only for
each viewport, followed by desktop --employee-only, --reviews-only and
--scheduling-only. Received grants/sessions and owned task/project/review rows
must be absent; the original data and primary administrator must be preserved.

## Failures investigated and preserved

| Attempt/boundary | Actual finding and correction |
| --- | --- |
| 5837ba16-1273-4c02-a8f9-581476a3e4cd | Desktop 0/4, three serial skips. The exact Current blocker fill waited 26,111 ms after a default value appeared inside the wrapping label. Added a unique explicit label/control association; exact locator and original limits retained. |
| fe282648-1cc7-4581-b001-178b9612afcc | Desktop 1/4, two skips. Exact Decision selection waited 41,186 ms because the existing review label included the select's options. Added explicit label/select association, preserving decision and self-approval controls. |
| b8eb70c5-842b-4b4f-ae33-a64b3377d077 | Retained workspace 2/6, three skips. Generic exact blocker text matched both read-only paragraph and the new editor. Scoped the same exact-text assertion to Task details. Privacy/status/completion checks unchanged; no service update needed. |
| 9e269c5c-3f0a-426f-81ae-014a9b68eadc | Retained retry 0/6, five skips, operator request timeout at its unchanged five-second limit before any identity was created. Receipt blocked, not clean; independent baseline proved zero owned data/identities and original preservation. A non-credentialed discovery check returned 200 in 300 ms before a fresh affected-scope run. No timeout/retry setting or identity-service change was made. |

Failure diagnostics retain an explicit original stage so asynchronous cleanup
cannot relabel the failing operation. All failed aggregates were preserved before
subsequent runs; none is counted as a pass. Completed fixture failures passed
scoped cleanup. The pre-identity failure had no owned identities/domain data,
with the unreceived operator grant addressed separately below.

After web builds, unrelated deploy Kafka health checks briefly failed while all
original data/credentials and owned-resource absence matched. The acceptance gate
stopped; no browser pass was claimed at that point. Kafka recovered without
intervention and the complete original 45-resource states passed before acceptance
resumed. No unrelated service was restarted/rebuilt or blamed as an established
cause of the application failures.

## Final cleanup, sign-out and preservation

The immutable fresh S16 baseline covers original people/work/calendar/history
rows, five realm identities/credentials/SMTP, primary ADMIN, all 45 Compose
resources, mounts, unaffected IDs, previous stopped states and the Git index.
Each successful scope and the final check matched it with no health exceptions
and no owned test data remaining. All cleanup remains exact and ownership-verified.

A separate inspection found an older master setup-operator session after the
unreceived grant. The owner explicitly approved signing out sessions for only
portal-bootstrap on 2 December 2026. Its exact master-realm account was verified
before account-scoped sign-out (204). Verification then found zero historical
setup sessions, preserved the separate application ADMIN's exact session IDs,
and revoked its own verification grant (204). Account credentials/data remained
unchanged. No application ADMIN sign-out, password reset or session-policy change
was performed. Only explicitly approved setup-account sessions were signed out.

Final local verdict: **READY FOR MANUAL REVIEW/STAGING**. No local acceptance
blocker remains. Owner website review and remote S16 CI remain outstanding before
closing S16 or merging. All work stays unstaged. No Git history/remote mutation
was performed; S17 has not started.

Original plan SHA-256:
08af1dd1024824bbc91d7f0433e2e35e45db8b3e7084c9650edb99314199d6fd.
