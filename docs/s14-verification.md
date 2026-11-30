# S14 extension verification

Status: **in progress - all scoped local checks passed; owner review and remote S14 CI remain**.
Updated: 1 December 2026. Branch: s14-extension-approvals.
Baseline: 30ad045 (merged S13); initial worktree and index were clean.
S13 post-merge CI success is owner-reported evidence.
The original development DOCX and Enterprise Task Platform chat were consulted.
The original plan remains unchanged. S15 has not started.

## Implemented scope

See s14-extension-contract.md. The existing project-work service owns pending
assignee-bound requests, immutable dependency-impact assessments, explicit
within-deadline/self/fallback approvals and atomic S10 owner decisions. Typed
GraphQL, generated operations, private service routes, BFF and contextual
leader/owner screens preserve the existing service boundaries.

Migration 0009_task_extensions adds three tables after 0008. Source migration
parity and PostgreSQL checks passed; retained evidence prevents downgrade.
No new dependency, service, port or .env change was introduced.

Final review reproduced two failures: reassignment and assignee deactivation
could strand a pending request and prevent the new assignee requesting. The
current owner/ADMIN can now assess that exact historical request as UNASSESSED
and record REQUEST_REPLAN without modifying task dates/progress/completion.
Current leaders/contributors cannot use this negative-resolution path. Positive
approval retains exact assignment, eligibility, freshness, self-confirmation,
current authority and fallback checks. Audit commits atomically, after which a
new eligible assignee can submit a distinct request. No schema change was needed.

## Final local results

| Check | Actual outcome |
| --- | --- |
| Full backend regression | 408 passed; zero failures/errors/skips |
| Focused S14 contracts | 33 passed; zero skips, including both stranded-request regressions |
| Structure/CI boundary regression | 35 passed; zero skips |
| Python CI lint/format | Passed with exact CI rule selection and 100-character line length |
| Web unit tests | 25 passed; zero skips |
| Frontend lint/types/format | Passed, including final seven-case browser specification |
| Production build | Passed with final product UI, impact display, extension routes and BFF |
| Schema/code generation | Export parity passed; repeat generation byte-identical; 16 inline browser operations validated |
| Final-image PostgreSQL | Passed: one concurrent approval winner, exact replay, preserved original schedule/deadline, verified owned cleanup |
| Final-image desktop extensions | 7/7 passed; zero skips; cleanup and health passed |
| Final-image tablet extensions | Fresh rerun 7/7 passed; zero skips; cleanup and health passed |
| Final-image mobile extensions | 7/7 passed; zero skips; cleanup and health passed |
| Retained S10 desktop owner decisions | 5/5 passed; zero skips; cleanup and preservation passed |
| Retained S12 desktop scheduling | 4/4 passed; zero skips; cleanup and preservation passed |
| Retained S13 desktop completion reviews | 5/5 passed; zero skips; cleanup and preservation passed |

Final clean browser receipts:

| Suite | Receipt |
| --- | --- |
| Desktop extensions | 46f6b700-bbf6-4c86-9c41-74f2cc25da71 |
| Tablet extensions | a0ea36cd-ac57-4008-b727-8878ed6c7a08 |
| Mobile extensions | fa15cca7-6c39-423e-a48a-b72fd7c158da |
| Owner decisions | 257a3c23-e127-4464-8e82-5c604f666524 |
| Scheduling | d02ed061-f9f0-44df-885f-09be958710ad |
| Completion reviews | a39bcf1d-c649-492d-b183-57d0483aaf43 |

Each focused extension run executed seven cases with one worker, zero retries
and unchanged timeouts. Coverage includes explicit self-approval, contributor
requests, stale-impact rejection, exact extension-scoped fallback/revocation,
beyond-deadline owner escalation, unknown pending/follow-up, reassignment
resolution, current-assignee continuity, privacy/origin and removed-leader denial.
A skip or discovery run is not counted as a pass.

## Runtime, cleanup and preservation

The owner approved three-service updates and scoped acceptance. A fresh S14
baseline was captured before any update: original company/work/review rows;
three accounts/profiles/company-role grants; five realm identities; primary ADMIN
and credential/SMTP digests; mounts; unaffected IDs; and 45 Compose resource
states (39 running healthy, six stopped). The baseline was never overwritten.

Only project-work, gateway and web were rebuilt/recreated. Migration head is
0009_task_extensions. The later diagnostic-only gateway update and final
project-work correction were each deployed only after the running source was
shown to differ. Final gateway/project-work source hashes match the workspace.

Every final successful suite produced all required scoped cleanup proofs.
Independent comparisons between suites and after the final retained suite passed:
original people/work/calendar/review rows, ADMIN credentials, Gmail settings,
mounts and unaffected container IDs preserved; owned test data absent; all 45
resource states correct, with no health exceptions. No unrelated service was
rebuilt, restarted or cleaned. No real email, intentional outage, new service,
volume cleanup or broad deletion was performed.

## Failed attempts and diagnostic limits

Sanitized artifacts remain under ignored test-results/reports/s14. No failed or
skipped attempt is counted as acceptance evidence.

- Initial desktop: operator token request timed out at the existing five-second
  limit, before fixture creation (0/6, five skips). Receipt was blocked. Independent
  preservation proved no disposable identity/domain rows were created. A same-Node
  diagnostic returned HTTP 200 in 527 ms and revoked its own grant. Cause unproven.
- Next desktop: HTTP 503 in the owner-fallback case (2/6, three skips). Cleanup and
  preservation passed. The original artifact did not identify the upstream exception
  or operation. Added safe categorical actor-lookup logging and an input-type
  operation label; nine affected API checks passed, including credential-redaction
  assertions. Only the changed gateway was updated. A fresh desktop passed 6/6.
- Initial tablet: connection reset in the beyond-deadline GraphQL step (3/6, two
  skips). Cleanup/preservation passed. Relevant containers remained healthy with
  zero restarts/OOM flags. No gateway category was recorded. Safe request-exception
  categories were added to the fixture without retry or HTTP-200 relaxation.
  Unchanged images then passed tablet 6/6 and mobile 6/6. Root cause unproven.
- Final-image first tablet: four passes, failure within unknown-impact continuity,
  two serial skips. Only the case boundary was captured; no exception or exact
  failing operation was available. Original receipt remained ready; independent
  preservation correctly failed because owned rows remained. The sanitized
  aggregate and original receipt were preserved before recovery. No timeout,
  assertion or image change preceded the fresh 7/7 tablet rerun.

The interrupted final-tablet run is 551f2b93-f5f0-4386-b4b2-9a43ee690294.
Recovery verified its exact disposable identity IDs, usernames, email/run markers
and creation windows. Existing ownership guards verified projects/tasks,
assignments and actors before child-first removal. Three Redis application
sessions were removed only after exact subject matching. Disposable accounts and
identities were removed; independent preservation then passed for all 45 resources
and original data. The recovery's own operator grant was revoked.

Revocation of the interrupted process's original operator grant cannot be proved
from its receipt: its refresh token existed only in memory. The private recovered
receipt explicitly records this gap and is not a normal clean receipt. A read-only
check still found one operator session predating fixture identity creation. No
unverified shared operator session was deleted. Natural expiry was subsequently verified under the unchanged master realm's
1800-second idle policy: no operator sessions started at or before the interrupted
run's first identity-creation time remained. The diagnostic's only current session
was its own freshly issued grant, which was revoked with HTTP 204. Sanitized
evidence is retained in operator-session-expiry.json. Historical revocation is
not claimed; session absence after natural expiry closes the live cleanup gap.

Source failures were also retained and resolved: inconsistent injected clocks in
an expiry fixture, an intentionally overdue competing-approval fixture corrected
to a future synthetic date, and two historical-schema owner tests needing guarded
extension-table lookup. Current readiness still requires the S14 schema. One
combined source invocation stalled; an isolated rerun passed without timeout
changes. Broader default lint settings reported baseline/style differences; the
exact CI checks passed and that invocation made no file changes. Existing
Starlette/httpx deprecation warnings remain.

## Reproduction and remaining gates

From the repository root, approved commands used:

```powershell
python scripts/extension-development.py up --apply-migration
python scripts/verify-extensions-postgres.py
python scripts/run-s1-acceptance.py --project desktop --extensions-only
python scripts/run-s1-acceptance.py --project tablet --extensions-only
python scripts/run-s1-acceptance.py --project mobile --extensions-only
python scripts/run-s1-acceptance.py --project desktop --owner-decisions-only
python scripts/run-s1-acceptance.py --project desktop --scheduling-only
python scripts/run-s1-acceptance.py --project desktop --reviews-only
```

The credential-safe wrapper runs Playwright from apps/web. CI retains four
independent lanes, one worker, zero retries and the existing 20-minute limits.
Full lifecycle requires 44 cases, nine receipts, eight domain-cleanup proofs and
four third-employee proofs. The full 44-case matrix and outage recovery were not
rerun locally for S14; remote S14 CI remains unverified. Owner website review and
remote S14 CI remain open. All scoped local acceptance and preservation checks
passed; S14 is not marked complete before those final review gates.

All 39 tracked/untracked deliverable paths were reviewed. Credential-pattern
scans found no matches; private runtime/test artifacts are excluded from the
change set. Read-only Git checks confirm the index remains empty and unchanged.
Nothing was staged, committed, pushed or branched. Original plan SHA-256:
08af1dd1024824bbc91d7f0433e2e35e45db8b3e7084c9650edb99314199d6fd.
