# S15 employee workspace verification

Status: **CI correction ready for manual review - fresh remote CI required**.
S15 remains in progress pending owner website review and remote S15 CI.
Date: 1 December 2026. Branch: s15-employee-workspace.
Baseline: 90098f0 (S14 PR39 merge). Initial worktree/index clean.
S14 PR-head CI run 46495570200 (#44) succeeded for
d443c90e7fd48973d7fe642f8b2fcbf829c3f501. This is PR-head evidence,
not a separate post-merge workflow. Remote S15 CI and owner website review remain pending.
The original development plan and Enterprise Task Platform chat were consulted.
The plan is unchanged. S16 has not started.

## Delivered scope and authorization

See s15-personal-work-contract.md. Added the employee shell, assigned projects,
current-assignee task details, original/current working-day dates, readiness,
existing progress/blocker display and structurally public colleague/prerequisite
summaries. Peer summaries contain only reference, title, assignee display name
and general status. Execution forms remain S16; extension forms remain S17.

People remains current account/profile/role authority. Project-work independently
checks issuer and active project membership; gateway exposes separate typed
personal/public views. Reassignment, membership removal and role change revoke
personal access. Own-task selection precedes pagination; peer private fields,
private sorting and unrelated projects are denied. Existing contextual leadership
remains separate from company roles and personal-task ownership.

The owner approved runtime updates and scoped tests. Only project-work, gateway
and web were recreated; final review corrections required only project-work/web.
No migration, new table/service/dependency/port, .env edit, real email, intentional
outage, volume cleanup or unrelated service change occurred. PostgreSQL remains
at existing migration 0009_task_extensions. SMTP/Gmail settings were preserved.

## Final source and build checks

| Check | Actual result |
| --- | --- |
| Focused personal-work domain/API tests | 35 passed; zero skips |
| Full new-backend source suites | 443 passed; zero skips |
| Repository structure | 38 passed |
| Web unit tests | 25 passed |
| Python CI lint and formatting | Passed |
| Web lint, typecheck and formatting | Passed |
| GraphQL schema/export and repeat code generation | Passed; byte-identical generated operations |
| Inline browser operations | 13 valid operations; both intentionally invalid privacy probes rejected |
| Production build | Passed, including final Docker web image |
| Runtime/source parity | Project-work/gateway source hashes and web query/CSS checks passed |
| Deliverable review | 38 tracked/untracked files; no migration or unrelated legacy edits |
| Credential-pattern/artifact scan | No matches; private runtime/build/test artifacts excluded |

Initial restricted web tests could not reach temporary loopback OIDC servers;
all 25 passed with local-server access and unchanged assertions. An initial local
Turbopack CSS child-worker failure left missing generated worker output. Failed
output was preserved privately; a fresh unchanged build and final Docker build
passed. No dependency, product timeout or assertion was changed to mask either.

## Final credentialed responsive acceptance

Root wrapper: `python scripts/run-s1-acceptance.py --project <viewport> --employee-only`.
It invokes Playwright from apps/web with one worker and zero retries. Each run
requires all six cases, zero skips, exact owned cleanup receipts and service checks.

| Project | Actual result | Cleanup and preservation |
| --- | --- | --- |
| desktop | 6/6 passed, zero skipped | Wrapper cleanup and independent 45-resource baseline passed |
| tablet | 6/6 passed, zero skipped | Wrapper cleanup and independent 45-resource baseline passed |
| mobile | 6/6 passed, zero skipped | Wrapper cleanup and independent 45-resource baseline passed |

The cases verify employee landing and honest empty states; own instructions,
schedule/readiness and safe prerequisites; existing started work with 35% progress,
private blocker and null approved completion; peer detail/filter, unrelated-project
and changed-role denial; immediate reassignment/membership revocation; keyboard
entry, 150-character account-name layout, navigation, logout and cookie removal.

Sanitized successful aggregates are under test-results/reports/s1 with per-project
employee-workspace filenames. Exact disposable ownership/cleanup receipts remain
in ignored local test evidence. Discovery, failed attempts and diagnostics do not
count as acceptance passes.

## Retained desktop checks

The explicit non-email set covers core authentication (7), membership (3),
scheduling (4), completion review (5), extensions (7), and manager projects (1).
All 27 required cases now have passing evidence across the recorded focused runs;
this is not a claim that one combined 27-case invocation passed.

| Scope | Actual final evidence |
| --- | --- |
| Core authentication | Six cases passed in the original core run; the remaining S3 case passed independently after fixture optimization (1/1, zero skips) |
| Membership | 3/3 passed; zero skips |
| Scheduling | 4/4 passed; zero skips |
| Completion reviews | 5/5 passed; zero skips after scoped recovery of the interrupted earlier attempt |
| Extensions | 7/7 passed; zero skips |
| Manager projects | 1/1 passed; zero skips after fixture optimization |

Each successful focused run passed wrapper cleanup and service checks plus an
independent comparison of original data, credentials, ADMIN, mounts, unaffected
IDs, Git index and all 45 resource states. Original failed aggregates and sanitized
boundary evidence remain preserved. No failed/skipped attempt counts as a pass.

The final administrator and manager-project evidence is stored in
`test-results/reports/s15/final-focused-admin.json` and
`test-results/reports/s15/final-focused-projects.json`. Both used the unchanged
45-second limit, one worker and zero retries. No service was restarted for these
corrections. Safe reporting exposes operation names, durations and source line
numbers, plus allowlisted runner categories/exit codes/signals; it omits raw
addresses, protocol parameters, headers and credentials. Full lifecycle
and S4 email checks retain their capture-only guard: they were not run locally
against Gmail. CI uses its isolated capture configuration. Full CI lifecycle now
requires 50 cases, ten receipts, nine domain proofs and five third-employee proofs;
its four independent lanes, one worker, zero retries and existing limits remain.
No recovery outage simulation was run or added to this runtime approval.

## Failures investigated and corrections

| Boundary | Actual failure and justified correction |
| --- | --- |
| GraphQL denial assertion | Private query was correctly rejected with data:null; the test incorrectly expected undefined. Require errors and data:null. |
| Zero-appointment overview | Generic project reader denied employees without appointments. Added a dedicated current-membership employeeProjects list returning an honest empty result; detail authorization remains strict. |
| Existing execution projection | IN_PROGRESS/AWAITING_REVIEW had null completion dates passed to UTC formatting. Two source cases reproduced the crash; guard null, retain actual approved completion, and add an existing-progress browser case. All three source states pass. |
| Long account name | Actual stylesheet probe reproduced mobile overflow at a valid 150-character name. Scoped minimum-width/wrapping rules fix it; all three final viewport cases pass. |
| Retained S8 navigation | The project card now opens the personal project page. The retained test expected membership roles immediately. It now verifies the project heading and follows the visible Project membership link before all unchanged role/authorization assertions. |
| Retained whole-case timeouts | Timings showed the administrator case used 45,563 ms with 16,322 ms of recorded browser operations; no individual browser action exceeded 3,392 ms. Read-only Docker samples measured repeated discovery at 670-771 ms. Fixtures now retain the initially verified immutable full container ID, eliminating repeated discovery while re-inspecting exact ID, Compose labels, running state and health on every use. Existing authorization/cleanup assertions and all time limits remain; both failed journeys passed after this change. |
| Fixture operator request | Several attempts timed out at the unchanged five-second request limit before identities were created. Sanitized worker tracing connected in 124 ms, then received no response headers before timeout. Root cause remains unproven; no identity restart, retry setting or timeout increase was used. Final three independent viewport runs passed. |

Failed run evidence was preserved before subsequent runs. Initial desktop
57f485d3-7285-4712-9f43-da4f76dbc037, corrected-image desktop
68945025-1ace-4dc5-b028-4625c818f6cc, tablet
e0287dd1-12fa-47c9-8e9f-d03bfdad5609 and final-six setup
c05ea656-c716-4f23-91af-00f31553d9d6 failed before fixture identities;
blocked receipts are not clean receipts or passes. Independent comparisons found
no owned domain/identity rows. The tablet attempt's wrapper restoration failed;
later healthy observations do not retroactively make that attempt pass.

Desktop 5a680cd7-9d2a-4340-b6be-a03adaa51261 failed the null assertion and
2c978f11-e9bf-42ed-a970-9a3fac4a0a6a failed the empty overview; both owned
fixtures were cleaned. Prior five-case desktop
09b40f5a-06da-4c34-a8bf-ef6fec38ecb8 passed before final review corrections;
it does not replace final six-case evidence. Final responsive run receipts (all cleaned): desktop
930e3f27-704f-4201-b910-130af0a2ac6a, tablet
5604fdd1-85c0-4da3-bcb5-544b0768f80c and mobile
ec85e2a4-a3f8-481f-a3ef-dbe508032699.

## Preservation and remaining gates

The fresh immutable baseline covers original people/work/calendar/history rows,
realm identity credentials and SMTP, primary ADMIN, all 45 Compose resources,
mounts, unaffected container IDs, stopped states and Git index. Each completed
final viewport run matched it with no owned test data remaining. Received grants and owned application
sessions from completed final runs passed scoped cleanup. The separate final
operator inspection confirmed zero historical master operator sessions: the
interrupted worker's session expired naturally under the existing 1800-second
idle policy. Its unavailable original grant was not directly revoked; current
session absence is independently verified. The diagnostic revoked its own grant.
No unverified shared operator session was deleted.

Unrelated Kafka and legacy RabbitMQ health commands intermittently timed out
while containers remained running, with zero restarts/OOM. Neither was changed.
A retained S13 attempt stopped after 1/5 passed with three serial skips and no
structured failure detail; its original receipt remained ready and independent
verification found owned rows. Recovery first verified exact run identities and
creation windows, removed only sessions with those subjects, then used existing
scoped cleanup for domain rows, peer/account records and identities. A separate
recovery proof and original failed aggregate were preserved; recovery is not an
acceptance pass. Independent original-data/credential/ADMIN checks and all 45
resource states passed after recovery. Original worker grants were not available
for direct revocation; the subsequent independent operator-session inspection
confirmed historical session absence after natural expiration.

Both brokers recovered without intervention; all 45 states matched after final viewport
runs. No broker cause was inferred from these symptoms.

Remaining workflow gates are owner website review and remote S15 CI after the
owner's manual staging/commit/push. No local acceptance blocker remains. S15 stays
in progress until those gates have evidence; S16 has not started. All changes
remain unstaged and the Git index matches the original empty baseline.

Original plan SHA-256:
08af1dd1024824bbc91d7f0433e2e35e45db8b3e7084c9650edb99314199d6fd.

Final local verdict: **READY FOR MANUAL STAGING**. S15 responsive acceptance
passed 18/18, all 27 retained cases have passing evidence across the recorded
focused runs, and source/build/lint/type/schema checks passed. Final preservation
and historical operator-session absence passed. All 38 deliverables remain
unstaged for owner review. No staging, commit, push, branch or remote operation
was performed.

## PR CI correction - 1 December 2026

CI run 46666960017 (#46), commit 50e301e3ac22c773860a7c6e71cc9acbf2ff136f,
failed six checks: three lifecycle lanes reached 49/50 (zero skips) and failed
S4's final landing assertion; mobile failed during Ubuntu package download;
the two summary gates correctly propagated those failures. Recovery's two outage
cases passed before its post-restoration lifecycle reached the same S4 assertion.
This remote run is failed, not acceptance evidence for the complete lifecycle.

S4 explicitly changes the disposable account from EMPLOYEE to HR before its
password reset. Its final expectation had incorrectly been changed to the
employee-only My workspace heading. The assertion now requires the exact
/auth/ready destination, secure sign-in heading and HR verified-account label.
Old-password rejection and absence of an application session for that rejected
attempt are unchanged. No authorization or product behavior is changed.

The mobile install log reports Ubuntu mirror connection timeouts and resource
unavailability, with APT exit 100, before stack startup. The CI browser setup now
sets Acquire::Retries to three on the ephemeral runner, then uses the unchanged
Playwright --with-deps chromium command. This retries package downloads only;
Playwright remains one worker/zero retries with unchanged case/job limits.
Cleanup is conditioned on the first stack-start step having succeeded, failed
or been cancelled. It still handles partial startup but skips an uninitialized
stack when installation failed. The success gates continue to fail closed.
The relocation record's normalized CI hash is updated.

No local Gmail configuration change, real email, migration, build or service
restart is needed. Local full S4 remains blocked by the intentional capture-mail
precondition; the local Gmail setting is preserved. Verification passed: targeted non-email HR account entry 1/1 (zero skips),
scoped cleanup and independent preservation across all 45 resources, frontend
lint/typecheck/format, all 38 structure tests (zero skips), YAML parsing and
browser-install shell syntax. Cleanup condition retains success/failure/cancelled
startup handling and skips only a never-started stack. The original pre-commit
baseline remains intact; a separate immutable post-commit baseline accounts for
the owner's commit 50e301e and verifies the current index is unchanged.
The complete corrected email journey and actual Ubuntu download must be proved
in a fresh remote CI run after the owner's manual commit/push. S15 remains in
progress and S16 has not started. No remote rerun or Git mutation was performed.
