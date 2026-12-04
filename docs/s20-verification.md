# S20 reporting verification

Status: **CI CORRECTIONS VERIFIED LOCALLY — REMOTE RERUN REQUIRED**.
Branch: `s20-role-reporting`. Remote CI and manual owner acceptance remain pending.
Initial worktree and Git index were clean. The original development plan and
Enterprise Task Platform chat were consulted. The owner selected queued CSV
reports, with permissions rechecked before download.

The owner approved the local
S20 runtime, initial report-store migration and scoped acceptance tests. All Linux
images built successfully before the approved update. Subsequent report-only
recovery and temporary Linux HR execution were separately approved. No real
email was sent.
No result is implied by test discovery or a skipped run. S21 has not started.

See [the reporting contract](s20-reporting-contract.md) for scope and authority.

## Source checkpoint — 4 December 2026

The role-scoped projections, dedicated jobs API/database schema, transactional
outbox, RabbitMQ/Celery worker/publisher, CSV download checks and responsive report
pages are implemented. No people or project-work migration is needed. The new
jobs store has one initial migration containing two tables. CI now retains all
prior gates and adds reporting source, PostgreSQL and full browser coverage.

| Check | Actual result |
| --- | --- |
| Full backend source suite | 618 passed; zero skips |
| Focused S20 source gate | 55 passed; zero skips; subset of the full suite |
| Structure/gate regressions | 48 passed; zero skips |
| Web units | 31 passed; zero skips |
| Frontend lint, formatting and typecheck | Passed |
| New jobs dependency audit | No known vulnerabilities |
| Reporting Compose configuration | Validated; five private report resources started under owner approval |
| Windows native production build | Failed during CSS child-worker startup; normal Linux production image passed |
| Real PostgreSQL / RabbitMQ / Celery execution | PostgreSQL concurrency, lease, redelivery and cleanup probe passed; desktop real-worker CSV passed |
| Desktop reporting journey | 7/7 passed; zero skips; scoped cleanup verified |
| Tablet reporting journey | 7/7 passed; zero skips; scoped cleanup verified |
| Mobile reporting journey | 7/7 passed; zero skips; scoped cleanup verified |
| Isolated report recovery | 4/4 desktop cases passed; zero skips; exact service restoration and scoped cleanup verified |
| Retained HR on Linux | 4/4 passed; zero skips; exact cleanup receipt verified; temporary container removed |
| Retained authentication core | 7/7 passed after the navigation expectation correction; zero skips |

The first web-unit invocation could not connect to its local OIDC fixture server
(`EACCES`); all 31 passed with local-network access. No authentication code changed.
The Windows production build exited while creating the CSS child worker, before a
connection was established, both with restricted and normal local process access.
No CSS syntax error was reported. The normal Linux image build passed before
any live update; no alternate build command or relaxed check was substituted.

A source regression found SQLAlchemy attempting to compare SQLite's naive stored
lease times with aware UTC times during ORM bulk-update synchronization. Fenced
updates now use database compare-and-set conditions without Python-side identity-map
evaluation; the regression suite passes. Initial combined-source collection also
identified missing gateway packages in the separate test environment; repository
lockfiles were installed there before rerunning the integrated gate.

Source tests cover real authorized calculations, blank unknown values, team versus
personal scopes, HR and peer privacy, dedicated delegation credentials, exact
request replay, requester-only access, CSV formula escaping, expiry, duplicate
execution, publication acknowledgement races, interruption recovery, fencing and
cleanup refusal for foreign or actively leased rows. Migration/model parity and
retained-data downgrade refusal pass on SQLite. Real PostgreSQL schema parity,
concurrent request replay, single execution lease, redelivery/recovery and exact
scoped cleanup also passed. No discovery or source-only result counts as a runtime acceptance pass.

The read-only preservation baseline includes 47 current Compose resources, existing
people/work rows, five realm identities, credential hashes, SMTP, primary ADMIN,
mounts, unaffected container IDs and the unchanged Git index. After the approved
update, all 47 original resources remain, with exactly five new report resources;
all 16 portal services are healthy. Existing row hashes, identities, credentials,
SMTP, primary ADMIN, mounts, unrelated container IDs and all 47 original resource
limits matched the baseline. Existing SwiftDrop state remains untouched.
S21 has not started. All changes remain unstaged.

## Retained navigation boundary

The first retained desktop authentication-core run passed 6/7 cases and failed
in S3's administrator navigation assertion at the prior line 1085. It still
required Reports to be absent. S20 intentionally adds the authorized Reports
page. The test now requires that exact link to be visible with `/admin/reports`
as its destination, while retaining the absence checks for unavailable Workflows
and Design system links. No runtime authorization, timeout or cleanup assertion
changed. The sanitized failed report and boundary summary were preserved before
the focused rerun. All 16 portal services and scoped cleanup passed after failure.

## Report recovery preflight

The five report resources belong to the separate Dailygo portal Compose project;
all are healthy and none exposes a public port. Only the report database and
broker mount persistent report-owned volumes. Recovery approval is separate from
the approved normal runtime acceptance. The proposed four desktop cases stop
only the report broker, publisher or worker, one at a time, retain all volumes,
and restart the exact verified target during cleanup even after failure. They
must verify retained queued work, one result after redelivery, and revocation
before execution. An independent all-16-service health and preservation check
must follow. This preflight preceded the separate owner approval. Recovery execution and its
actual final results are recorded below.

The updated administrator navigation regression passed in the retained desktop
7/7 authentication-core rerun, with zero skips and verified scoped cleanup.
Frontend lint/typecheck passed after the two-line test correction. GraphQL code
generation reproduced the generated source exactly. A deliverable scan found no
configured credentials or generated runtime artifacts among the changed and
untracked files. The protected original plan remains unchanged. S21 has not
started; all edits remain unstaged.

## Retained HR runner interruption and scoped recovery

The retained desktop HR run passed 3/4 cases, with zero skips. During the final
current-role revocation case, the native Windows Playwright worker exited with
code 3221226505. This is an incomplete runner result, not a passing authorization
check. Sanitized evidence was preserved in the local S20 report directory.
No application assertion or timeout was changed to mask the interruption.

The interrupted run left its cleanup receipt unfinished. Recovery verified both
disposable identities against exact IDs, usernames, run attributes and creation
windows before signing out their sessions and removing only their scoped domain,
organization, account and identity records. ADMIN was explicitly excluded; the
recovery operator's own grant was revoked. The full preservation baseline then
passed, including existing database rows, identities/credentials/SMTP, primary
ADMIN, mounts, unrelated containers and staged Git contents. All 16 portal
services are healthy. A temporary Linux runner and its exact removal require
separate approval before retrying this retained HR scope.

At that pre-recovery checkpoint the work was not ready for staging: the retained
HR rerun and report outage/recovery tests were still outstanding. Their subsequent
actual results are recorded below; the earlier failure is not counted as a pass.

## Linux retained HR completion

The first Linux attempt reached the HR checks but failed its cleanup assertion:
the reused runner image contained an older root project fixture without S19's
ownership-history count. The current fixture independently showed every scoped
domain count was zero. Exact-run identity ownership was verified again before
completing account/identity cleanup. This failure was preserved separately from
the Windows worker crash.

The runner now receives current repository root test fixtures as well as current
web tests, instead of reusing the image's old fixture copy. With that correction,
all four retained desktop HR cases passed, including current-role revocation,
with zero skips and the exact scoped cleanup receipt verified. Evidence was
exported before the exact labelled temporary container was removed. No portal,
legacy or SwiftDrop service was recreated for this rerun. No application
assertion, authorization policy or timeout was relaxed.

## Final local acceptance — 4 December 2026

The owner separately approved the report-only outages and the temporary Linux HR
runner/removal. All four report recovery cases ran on desktop with one worker,
zero retries and zero skips:

- Broker stopped: the confirmed request remained pending in its outbox without a
  CSV or execution attempt; live reporting remained available. After restart it
  completed. Two real broker redeliveries drained without increasing the single
  execution attempt or creating another request/result.
- Publisher stopped: the exact request remained pending and unpublished, without
  a CSV or attempt; it completed after publisher restoration.
- Worker stopped: the exact request was broker-confirmed while still pending,
  with no CSV or attempt; it completed after worker restoration.
- Worker stopped and requester authority revoked: the queued request was denied
  after restoration and never acquired a CSV result. The disposable role change
  was restored before scoped cleanup.

Each target's exact Compose ownership, original container ID, healthy state and
absence of public ports was verified before stopping it. Per-case finally/hook
restoration and the independent wrapper health pass verified all 16 portal
services healthy afterward. No report database, legacy or SwiftDrop service was
stopped, recreated or removed. No volume or queue was removed. The four-case
scope is explicit opt-in and is included in the isolated CI recovery job;
normal viewport suites never run intentional outages implicitly.

Final browser evidence is 21/21 reporting cases (7 each desktop/tablet/mobile),
4/4 desktop report recovery, 7/7 retained desktop authentication core and 4/4
retained desktop HR in Linux. All final scopes have zero skips. Scoped receipts
verify owned report/outbox rows, sessions, accounts and identities removed, with
primary ADMIN excluded and setup grants revoked. PostgreSQL schema/concurrency,
lease/redelivery and scoped cleanup checks passed. Full backend source evidence
remains 618/618, focused reporting 55/55, web units 31/31 and structure 48/48;
the source scopes overlap and are not added together. Updated recovery code
passed frontend lint/typecheck/formatting and the full Python lint/format checks.
GraphQL code generation reproduced the current generated source exactly.

An independent final preservation comparison passed for all original people/work
rows, realm identity/credential/SMTP hashes, primary ADMIN, mounts, unaffected
container IDs and all 47 original CPU/memory/process limits. Exactly the approved
five report resources were added, giving 52 Compose resources overall. No owned
S20 test rows remain, and the approved temporary Linux test container is absent.
The staged-entry index digest remains
`0438553b21dd8a7e63df37b2088178cde25574385e2bb5bde40b2c63d3f6d208`;
HEAD is unchanged and `git diff --cached --name-only` is empty.

Verdict: **READY FOR MANUAL REVIEW AND STAGING**. The native Windows production
build's CSS worker issue and native browser-worker interruption remain recorded
platform limitations; the normal deployed Linux production build and required
retained HR scope passed. No application service rebuild was used to fix the test
runner fixture issue. Remote CI and owner review still must pass before merge;
this record does not claim those results or start S21. The original plan is
unchanged. Nothing was staged, committed or pushed.

Proposed commit: `add S20 authorized role reports and durable CSV exports`.

## PR 46 CI correction — 4 December 2026

The owner committed S20 as `147697c1ad35fc74b5eced6af66f1a7b6e5f3854` and
opened PR 46. [CI run 60](https://github.com/SharanenS/Task-management-platform/actions/runs/47360813120)
reported four failures, two cancellations and eight successful checks. The two
aggregate failures correctly followed underlying failures/cancellations; their
fail-closed conditions remain intact. Sanitized boundary evidence is retained
locally. The actual first boundaries were:

| Scope | Actual remote result and diagnosis |
| --- | --- |
| Account Entry and Server Authorization | Dependency installation failed before source tests: gateway pinned `python-dateutil==2.9.0.post0`, while jobs pinned `4.0.0` in the same install. |
| Desktop portal | Ten PostgreSQL scopes passed; the retained account probe rejected the five report service names as unexpected. Browser acceptance did not start. |
| Tablet portal | Cancelled at the unchanged 20-minute job limit during the full lifecycle; no assertion failure was reported in its available log. |
| Recovery portal | Authentication outages passed 2/2 and post-restoration full desktop passed 77/77, zero skips, with scoped cleanup. The job hit its 20-minute limit during the later report-recovery step. |
| Mobile portal | Full lifecycle passed 77/77, zero skips, with scoped cleanup. |

Jobs now pins the same compatible date-library version as gateway. The exact
combined CI install resolves with all existing service/test locks still pinned;
focused reporting tests run with `2.9.0.post0`. The retained account preflight
adds only the exact five report names, retaining ownership, port and unrelated
service rejection. Its three live PostgreSQL account/organization probes now
pass, including scoped rollback and last-administrator preservation.

CI logs showed repeated cached exports followed by readiness cycles while each
historical stage reapplied the same current source. CI now opts into exact-image
reuse through `TASKSPACE_CI_BUILD_ONCE=1`, additionally requiring
`GITHUB_ACTIONS=true`. Before reusing an image, the helper hashes current tracked
context/security content plus resolved build settings and verifies the exact
current image ID against its successful build receipt. Changed source, build
options, missing/replaced images or a previous failure trigger a build. The
receipt is local to the fresh CI job. Local development behavior is unchanged.
All migration, update, readiness, health, authorization, cleanup and acceptance
commands remain in place. No timeout increased and no suite was removed or
reclassified as passing.

Verification after these corrections: 57/57 structure/runtime regressions, zero
skips (including eight image-reuse safeguards and the exact preflight allowlist);
55/55 focused reporting source tests, zero skips; exact combined dependency
resolution passed; full Python lint/format and whitespace checks passed. The
independent preservation check again verifies original people/work rows,
identities/credentials/SMTP, primary ADMIN, mounts, unaffected container IDs and
all original resource limits; all 16 portal services are healthy and scoped test
data is absent. No service was rebuilt, stopped or recreated during this CI fix.
The Git baseline now reflects the owner's committed S20 HEAD; these correction
edits remain unstaged, with HEAD and staged entries unchanged.

The original local browser/build evidence remains valid for the unchanged
application source. A new remote CI run is required to establish successful
fresh-checkout installation and completion within the unchanged job deadline;
local unit tests do not prove that timing result. Do not merge PR 46 until all
required checks pass. The original plan is unchanged and S21 has not started.


The amended jobs lock also passed the supported OSV vulnerability audit with no
known vulnerabilities. The initial PyPI audit lookup hit a network read timeout;
that lookup is not counted as a pass, and no timeout or vulnerability threshold
was changed. The full combined dependency dry run resolved 76 packages without
conflicting pins. Final Git checks confirm no staged changes and unchanged HEAD.
Proposed follow-up commit: `fix S20 CI dependency and runtime verification setup`.
