# S19 employment lifecycle verification

Status: **READY FOR MANUAL REVIEW AND STAGING — local acceptance passed**.
Formal closure remains subject to owner website review and remote CI.
Baseline: `8ba5735`; branch: `s19-employment-lifecycle`.
Verification dates: 3–4 December 2026. The initial working tree and index were clean.
The original development plan remains unchanged. S20 has not started.

## Delivered scope

HR and ADMIN can coordinate directory-first onboarding, basic employment transfers
and offboarding, with versioned cases and retained action history. Only ADMIN can
resolve account requests, after verifying the existing account-operation outcome.
Lifecycle commands do not grant roles, create login credentials or send email.
Offboarding fails closed until account deactivation and all work/reporting handovers
are complete. HR sees counts only, without private project/task or account details.

Only the current project owner or ADMIN can transfer ownership to an active MANAGER
or ADMIN. The previous owner loses authority immediately. Creator, original
commitments, assignments, reviews and decisions remain intact. See
[s19-lifecycle-contract.md](s19-lifecycle-contract.md) for exact state and authority rules.

The approved additive migrations are applied:

- People: `0005_employment_lifecycle` (two tables).
- Project-work: `0011_project_handover` (one history table).

Both migrations match model metadata and refuse downgrade over retained history.
Only people, project-work, gateway and web were rebuilt/recreated. No new service,
credential, volume cleanup or intentional outage test was introduced. The normal
Linux production web build and running-image parity passed. Following the pause,
the existing 11 portal containers were restarted without rebuilding them.

## Actual verification

| Check | Result |
| --- | --- |
| Full backend source suite | 563 passed; zero skips |
| Focused S19 source gate | 51 passed; zero skips |
| Repository structure and gate regressions | 43 passed; zero skips |
| Web unit tests | 31 passed; zero skips |
| Python lint / formatting | Passed; 211 files formatted correctly |
| Web formatting / lint / typecheck | Passed |
| Executable GraphQL schema and generated operations | Passed; generation reproduces the exact checked output |
| Linux production web build and image parity | Passed |
| PostgreSQL lifecycle concurrency | Passed; one open case, exact replay, grants unchanged, scoped cleanup |
| PostgreSQL ownership concurrency | Passed; one winning transfer, stale competitor rejected, commitments retained, scoped cleanup |
| S19 desktop | 6/6 passed; zero skips; scoped cleanup passed |
| S19 tablet | 6/6 passed; zero skips; scoped cleanup passed |
| S19 mobile | 6/6 passed; zero skips; scoped cleanup passed |
| Retained desktop HR / authentication / project checks | 4/4, 7/7 and 1/1 passed respectively; zero skips; cleanup passed per scope |
| Production npm audit | Zero vulnerabilities |
| People / project-work / gateway dependency lock audits | No known vulnerabilities |
| Final preservation and scoped session inspection | Original data, credentials, ADMIN, mounts, unaffected IDs and index preserved; resource limits unchanged on all 46 originals; owned sessions absent; two unrelated stopped SwiftDrop services explicitly accepted by the owner; no unaccepted health exceptions |

Browser commands run from the repository root; the wrapper executes Playwright
from `apps/web`, with one worker and zero retries:

```text
python scripts/run-s1-acceptance.py --project desktop --lifecycle-only
python scripts/run-s1-acceptance.py --project tablet --lifecycle-only
python scripts/run-s1-acceptance.py --project mobile --lifecycle-only
python scripts/run-s1-acceptance.py --project desktop --hr-only
python scripts/run-s1-acceptance.py --project desktop --auth-core-only
python scripts/run-s1-acceptance.py --project desktop --projects-only
```

Source and database checks:

```text
python scripts/run-s19-source-checks.py
python scripts/run_structure_tests.py
python scripts/verify-lifecycle-postgres.py
```

The six S19 cases cover confirmed responsive onboarding requests; ADMIN outcome
verification and declined history; versioned employment transfer without role
changes; current-owner/ADMIN handover and immediate revocation; verified account
deactivation and blocked offboarding before reporting handover; and HR privacy,
exact-origin rejection and immediate role revocation. No skip or discovery run is
counted as acceptance. Full lifecycle and real-email capture guards remain intact;
local retained authentication uses the explicit non-email scope. Existing CI
requires all viewport suites, recovery and prior acceptance gates as before.

## Diagnosed failures and corrections

- Initial schema consistency failed before schema export. The executable schema
  and generated operations were regenerated and verified.
- People startup failed because a new `httpx` import was absent from that image.
  The private responsibility call now uses bounded, no-redirect standard-library
  HTTP with a validated configured origin. Only people was rebuilt for this fix;
  no dependency or lockfile was changed.
- A local build logger failed to encode a Unicode character. Image/revision
  inspection identified what had completed, avoiding duplicate rebuilds.
- First desktop run: 0/6 passed, five skipped. A synthetic reproduction confirmed
  an exact label-lookup mismatch. Exact accessible combobox-role selectors fixed
  the test without changing the valid form or relaxing matching.
- Second desktop run: 4/6 passed, one skipped. A local variable shadowed the earlier
  employee fixture in the offboarding test. It was renamed; lint/types passed
  before rerun. Corrected desktop acceptance then passed all six cases.
- The owner requested a pause during the first tablet attempt, after five cases
  reported success. It stopped during domain cleanup and does not count as a pass.
  After Docker resumed, recovery verified all three exact disposable identities
  by ID, username, email, run marker and creation window; preserved the primary
  ADMIN; removed only owned lifecycle/organization/project/account data; verified
  provider-session removal and zero matching Redis sessions; deleted the three
  owned identities; and revoked the recovery operator grant. The fresh full tablet
  run then passed with a complete scoped-cleanup receipt.
- The old S18 audit launcher lacked its Python module. The intact S17 audit
  environment audited all three current service locks successfully.

Sanitized reports remain locally under `test-results/reports/s19` and the focused
wrapper reports under `test-results/reports/s1`. They are ignored artifacts, not
commit content. Diagnostics exclude credentials, raw OIDC addresses and query
parameters. No assertion, timeout, retry policy or cleanup guard was weakened.

## Preservation and review

The fresh baseline covers 46 original Compose resources, original people/work
rows, realm identities/credential hashes/SMTP, primary ADMIN, mounts, unaffected
container IDs, resource limits and the Git index. The final data comparison passed:
original people/work rows and organization data match; no owned S19 records remain;
realm identities, credential hashes and SMTP match; primary ADMIN is preserved;
mounts and unaffected container IDs match; all 46 original resource limits match.
All 11 portal services and 26 old Project2.0 services are healthy.
The only remaining health differences are SwiftDrop PostgreSQL and its local
email inbox, both stopped with exit 255 following the Docker restart, without OOM
or a recorded startup error. Their containers/mounts remain unchanged. The owner explicitly directed leaving SwiftDrop untouched and focusing on Dailygo.
These two stopped services are accepted external exceptions, not failed Dailygo
checks; no changes were made to them. No unaccepted health exceptions remain.

Read-only Redis inspection found zero remaining application sessions for all 23
receipt-owned subjects from S19 and its retained checks. Provider inspection found zero historical setup-account
sessions; the diagnostic grant was revoked in cleanup. The primary ADMIN remains
enabled, and no application ADMIN session was signed out by S19.
Docker restart independently started a new unrelated service; it is recorded
separately and is not changed or removed by S19. It also restarted SwiftDrop Kafka;
the owner approved restoring that exact container to its previously stopped state.
Its ownership and mounts were verified before stopping it; nothing was removed.
Legacy RabbitMQ's previously approved full-host CPU setting remains unchanged.

The complete tracked/untracked change set has been reviewed for configured
credentials, generated artifacts, authorization boundaries and schema consistency.
The scan found no configured credentials or local test artifacts in deliverables.
Ten existing Python files have formatting-only import changes required by the
current formatter; they contain no behaviour changes. No legacy source or
requirements lockfile was changed. Generated GraphQL source is intentional.

The immutable plan SHA256 is
`08af1dd1024824bbc91d7f0433e2e35e45db8b3e7084c9650edb99314199d6fd`.
The Enterprise Task Platform chat was checked and has no newer plan revision.
No `.env` change, staging, commit, push, branch change or PR operation was performed.
Final read-only Git verification confirms the original index digest is unchanged
and no changes are staged. Browser acceptance totals 18 S19 cases across three
viewports and 12 retained desktop cases; every required case actually ran.
Owner website review and remote CI remain manual gates; S19 is not formally closed.

Proposed commit message: `add S19 employment lifecycle and audited project handover`.

## Final handoff

All required local S19 acceptance is supported by executed evidence: 18 lifecycle
browser cases, 12 retained desktop cases, PostgreSQL concurrency and cleanup probes,
563 backend tests, 31 web units and 43 structure checks. The 51-case S19 gate is a
subset of the backend suite. There are no remaining Dailygo implementation or local
acceptance blockers. Failed/interrupted attempts remain recorded and are not counted.

The interrupted run was recovered through verified scoped cleanup before fresh
acceptance. Final owned application-session count is zero for 23 receipt-owned
subjects; setup-account session count is zero. Existing data, primary ADMIN,
credential hashes, Gmail configuration, mounts, unaffected containers, original
resource limits and the index are preserved. Kafka is stopped as approved; the
other two SwiftDrop services remain untouched as explicitly directed.

The 68 changed/untracked deliverable files contain the intended S19 implementation,
contracts, verification, schema/code generation and CI integration, plus the noted
formatting-only imports. Configured-credential and generated-artifact scans passed.
Nothing has been staged. The Git index matches its original SHA256 digest
`d632f5953ff740df8e486c7ec3b948fb9b8aa8f2ea6cd249561a1b114d7107da`.
The branch remains `s19-employment-lifecycle`. The authoritative plan is unchanged;
S20 has not started. Owner staging, commit, push and remote CI are still pending.

## CI startup prerequisite correction — 4 December 2026

PR #45, commit `a9f87e8`, workflow run `47296241108` failed in the same setup
step for desktop, tablet, mobile and recovery: `Apply isolated employee workspace
and execution`. None of those jobs reached browser acceptance. Authentication
Lifecycle and Recovery and the final quality gate failed as dependent summaries;
the other eight jobs passed. Teardown succeeded in all four affected jobs.

The employee startup script required the literal old head
`0010_coordination_responses (head)`. Earlier CI setup upgrades project-work to
the repository's latest migration, now `0011_project_handover (head)`, so that
valid schema was rejected before building/updating services. The focused startup
regression reproduced this failure before the correction. Local acceptance had
used the already-applied S19 runtime and did not exercise this older startup wrapper.

The prerequisite now accepts an exact single supported head: the previous S17
head or the current S19 head. Older, unknown, prefixed and multiple-head output,
and any nonzero schema-command result, still fail before a build or update.
Failed builds still prevent service recreation. Four regression tests cover these
paths; they are included in the mandatory structure suite, whose minimum is now 47.
No CI job, acceptance assertion, cleanup guard, timeout or retry was relaxed.

The actual local database reports `0011_project_handover (head)`. The corrected
startup path accepted that real output with all build/update operations intercepted;
no rebuild, service recreation, migration, identity or data mutation was performed.
Sanitized excerpts for all four failed jobs and the real-schema check are retained
under the ignored `test-results/reports/s19` directory. No remote job was rerun.

Verification: **47/47 structure tests passed, zero skips**, including the four new
startup regressions. Python lint passed; all 48 script/structure files passed the
format check. Whitespace checks passed. Read-only Git checks confirm the index is
unchanged and empty of staged changes. The previously passing local browser
results remain historical evidence; a fresh remote workflow
on the corrected commit is still required before merge. These corrective edits
remain unstaged for owner review.
