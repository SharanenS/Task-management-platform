"""Verify isolated S1 browser acceptance, restoration and zero-skip execution."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "taskspace-portals-development"
# Explicit non-email regression set. Full lifecycle and S4 retain the capture-only guard.
CORE_AUTH_GREP = (
    "protected entry and responsive sign-in|invalid sign-in is rejected|"
    "valid sign-in, cookie privacy|callback tampering and cross-origin authentication|"
    "nonce mismatch rejects|S2 current account status|S3 administrator workspace"
)


def inventory() -> list[dict]:
    ids = subprocess.run(
        ["docker", "ps", "-aq"], capture_output=True, text=True, check=True
    ).stdout.split()
    if not ids:
        return []
    return json.loads(
        subprocess.run(
            ["docker", "inspect", *ids], capture_output=True, text=True, check=True
        ).stdout
    )


def health(item: dict) -> tuple:
    return (
        item["Id"],
        item["State"]["Running"],
        item["State"].get("Health", {}).get("Status"),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", choices=("desktop", "tablet", "mobile"), default="desktop")
    parser.add_argument("--recovery", action="store_true")
    parser.add_argument("--account-entry-only", action="store_true")
    parser.add_argument("--admin-only", action="store_true")
    parser.add_argument("--accounts-only", action="store_true")
    parser.add_argument("--organization-only", action="store_true")
    parser.add_argument("--calendar-only", action="store_true")
    parser.add_argument("--projects-only", action="store_true")
    parser.add_argument("--membership-only", action="store_true")
    parser.add_argument("--coordination-only", action="store_true")
    parser.add_argument("--owner-decisions-only", action="store_true")
    parser.add_argument("--tasks-only", action="store_true")
    parser.add_argument("--scheduling-only", action="store_true")
    parser.add_argument("--reviews-only", action="store_true")
    parser.add_argument("--extensions-only", action="store_true")
    parser.add_argument("--employee-only", action="store_true")
    parser.add_argument("--execution-only", action="store_true")
    parser.add_argument("--interactions-only", action="store_true")
    parser.add_argument("--hr-only", action="store_true")
    parser.add_argument("--lifecycle-only", action="store_true")
    parser.add_argument("--reports-only", action="store_true")
    parser.add_argument("--report-recovery-only", action="store_true")
    parser.add_argument("--auth-core-only", action="store_true")
    args = parser.parse_args()
    if args.report_recovery_only and args.project != "desktop":
        raise RuntimeError("Report recovery is desktop only")
    focuses = [
        args.account_entry_only,
        args.admin_only,
        args.accounts_only,
        args.organization_only,
        args.calendar_only,
        args.projects_only,
        args.membership_only,
        args.coordination_only,
        args.owner_decisions_only,
        args.tasks_only,
        args.scheduling_only,
        args.reviews_only,
        args.extensions_only,
        args.employee_only,
        args.execution_only,
        args.interactions_only,
        args.hr_only,
        args.lifecycle_only,
        args.reports_only,
        args.report_recovery_only,
        args.auth_core_only,
    ]
    if sum(focuses) > 1 or (args.recovery and any(focuses)):
        raise RuntimeError("Acceptance focus cannot run outages or another focus")
    receipt_dir = ROOT / ".local/auth/runs"
    prior_receipts = set(receipt_dir.glob("*.json"))
    before = inventory()
    legacy = {
        x["Id"]: health(x)
        for x in before
        if x["Config"]["Labels"].get("com.docker.compose.project")
        == "enterprise-task-platform-phase2"
    }
    owned = [
        x for x in before if x["Config"]["Labels"].get("com.docker.compose.project") == PROJECT
    ]
    expected_services = {
        "web",
        "identity",
        "identity-db",
        "auth-sessions",
        "gateway",
        "people",
        "people-db",
        "mailbox",
    }
    calendar_services = {"project-work", "project-work-db"}
    actual_names = {x["Config"]["Labels"].get("com.docker.compose.service") for x in owned}
    if "notifications" in actual_names:
        expected_services.add("notifications")
    if actual_names & calendar_services:
        expected_services |= calendar_services
    if (
        args.calendar_only
        or args.projects_only
        or args.membership_only
        or args.coordination_only
        or args.owner_decisions_only
        or args.tasks_only
        or args.scheduling_only
        or args.reviews_only
        or args.extensions_only
        or args.employee_only
        or args.execution_only
        or args.interactions_only
        or args.reports_only
        or args.report_recovery_only
    ) and not calendar_services <= actual_names:
        raise RuntimeError("Calendar services are required")
    if args.interactions_only and "notifications" not in actual_names:
        raise RuntimeError("S17 notifications service is required")
    report_services = {"jobs", "report-db", "report-broker", "report-worker", "report-publisher"}
    if actual_names & report_services:
        expected_services |= report_services
    if (args.reports_only or args.report_recovery_only) and not report_services <= actual_names:
        raise RuntimeError("All five report resources are required")
    expected_count = len(expected_services)
    service_names = [x["Config"]["Labels"].get("com.docker.compose.service") for x in owned]
    if (
        len(owned) != expected_count
        or set(service_names) != expected_services
        or any(
            not x["State"]["Running"] or x["State"].get("Health", {}).get("Status") != "healthy"
            for x in owned
        )
    ):
        raise RuntimeError(f"{expected_count} healthy isolated portal services are required")
    from email_delivery import assert_capture_delivery

    if not (
        args.reports_only
        or args.report_recovery_only
        or args.lifecycle_only
        or args.hr_only
        or args.auth_core_only
        or args.admin_only
        or args.account_entry_only
        or args.organization_only
        or args.calendar_only
        or args.projects_only
        or args.membership_only
        or args.coordination_only
        or args.owner_decisions_only
        or args.tasks_only
        or args.scheduling_only
        or args.reviews_only
        or args.extensions_only
        or args.employee_only
        or args.execution_only
        or args.interactions_only
    ):
        assert_capture_delivery()
    env = os.environ.copy()
    if args.report_recovery_only:
        env["S20_REPORT_RECOVERY"] = "1"
    if args.recovery:
        if args.project != "desktop":
            raise RuntimeError("Recovery runs are desktop-only")
        env["S1_RECOVERY"] = "1"
    specs = (
        ["tests/e2e/recovery.spec.ts"]
        if args.recovery
        else (
            ["tests/e2e/report-recovery.spec.ts"]
            if args.report_recovery_only
            else ["tests/e2e/role-reporting.spec.ts"]
            if args.reports_only
            else ["tests/e2e/employment-lifecycle.spec.ts"]
            if args.lifecycle_only
            else ["tests/e2e/hr-employment.spec.ts"]
            if args.hr_only
            else ["tests/e2e/employee-interactions.spec.ts"]
            if args.interactions_only
            else ["tests/e2e/employee-execution.spec.ts"]
            if args.execution_only
            else ["tests/e2e/employee-workspace.spec.ts"]
            if args.employee_only
            else ["tests/e2e/extensions.spec.ts"]
            if args.extensions_only
            else ["tests/e2e/completion-reviews.spec.ts"]
            if args.reviews_only
            else ["tests/e2e/task-scheduling.spec.ts"]
            if args.scheduling_only
            else ["tests/e2e/task-breakdown.spec.ts"]
            if args.tasks_only
            else ["tests/e2e/owner-decisions.spec.ts"]
            if args.owner_decisions_only
            else ["tests/e2e/project-coordination.spec.ts"]
            if args.coordination_only
            else ["tests/e2e/project-membership.spec.ts"]
            if args.membership_only
            else ["tests/e2e/manager-projects.spec.ts"]
            if args.projects_only
            else ["tests/e2e/authentication.spec.ts"]
        )
    )
    if not args.recovery and not any(focuses):
        specs.append("tests/e2e/manager-projects.spec.ts")
        specs.append("tests/e2e/project-membership.spec.ts")
        specs.append("tests/e2e/project-coordination.spec.ts")
        specs.append("tests/e2e/owner-decisions.spec.ts")
        specs.append("tests/e2e/task-breakdown.spec.ts")
        specs.append("tests/e2e/task-scheduling.spec.ts")
        specs.append("tests/e2e/completion-reviews.spec.ts")
        specs.append("tests/e2e/extensions.spec.ts")
        specs.append("tests/e2e/employee-workspace.spec.ts")
        specs.append("tests/e2e/employee-execution.spec.ts")
        specs.append("tests/e2e/employee-interactions.spec.ts")
        specs.append("tests/e2e/hr-employment.spec.ts")
        specs.append("tests/e2e/employment-lifecycle.spec.ts")
        specs.append("tests/e2e/role-reporting.spec.ts")
    try:
        result = subprocess.run(
            [
                "node",
                "node_modules/@playwright/test/cli.js",
                "test",
                *specs,
                "--project=" + args.project,
                "--workers=1",
                "--retries=0",
                *(["--grep", CORE_AUTH_GREP] if args.auth_core_only else []),
                *(["--grep", "S2 current account status"] if args.account_entry_only else []),
                *(["--grep", "S3 administrator workspace"] if args.admin_only else []),
                *(["--grep", "S4 account creation"] if args.accounts_only else []),
                *(["--grep", "S5 company structure"] if args.organization_only else []),
                *(["--grep", "S6 versioned working calendar"] if args.calendar_only else []),
            ],
            cwd=ROOT / "apps/web",
            env=env,
            check=False,
        )
        code = result.returncode
    finally:
        for item in owned:
            service = item["Config"]["Labels"].get("com.docker.compose.service")
            current = next((x for x in inventory() if x["Id"] == item["Id"]), None)
            if (
                current
                and not current["State"]["Running"]
                and (
                    (args.recovery and service in {"identity", "auth-sessions"})
                    or (
                        args.report_recovery_only
                        and service in {"report-broker", "report-worker", "report-publisher"}
                    )
                )
            ):
                subprocess.run(["docker", "start", item["Id"]], capture_output=True, check=True)
        deadline = time.monotonic() + 45
        while True:
            after = inventory()
            own_after = [x for x in after if x["Id"] in {v["Id"] for v in owned}]
            if len(own_after) == expected_count and all(
                x["State"]["Running"] and x["State"].get("Health", {}).get("Status") == "healthy"
                for x in own_after
            ):
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("Authentication service restoration failed")
            time.sleep(1)
        if {x["Id"]: health(x) for x in after if x["Id"] in legacy} != legacy:
            raise RuntimeError("Legacy service state changed during acceptance")
        print(
            f"{expected_count} portal services healthy; legacy service IDs and health unchanged.",
            flush=True,
        )
    if not args.recovery:
        created_receipts = set(receipt_dir.glob("*.json")) - prior_receipts
        if not created_receipts or (
            code == 0 and len(created_receipts) != (1 if any(focuses) else 15)
        ):
            raise RuntimeError("Acceptance identity creation scope was incomplete")
        for path in created_receipts:
            receipt = json.loads(path.read_text(encoding="utf-8"))
            if (
                args.tasks_only
                or args.scheduling_only
                or args.reviews_only
                or args.extensions_only
                or args.employee_only
                or args.execution_only
                or args.interactions_only
            ) and not (
                receipt.get("peerIdentityRemoved") is True
                and receipt.get("peerAccountRemoved") is True
            ):
                raise RuntimeError("Scoped third employee cleanup was not verified")
            if (
                args.tasks_only
                or args.scheduling_only
                or args.reviews_only
                or args.extensions_only
                or args.employee_only
                or args.execution_only
                or args.interactions_only
            ) and receipt.get("taskCleanupVerified") is not True:
                raise RuntimeError("Scoped task cleanup was not verified")
            if args.scheduling_only and not (
                receipt.get("scheduleCleanupVerified") is True
                and receipt.get("sessionCleanupVerified") is True
            ):
                raise RuntimeError("Scoped schedule cleanup was not verified")
            if (
                args.extensions_only
                or args.employee_only
                or args.execution_only
                or args.interactions_only
            ) and not all(
                receipt.get(k) is True
                for k in (
                    "extensionCleanupVerified",
                    "reviewCleanupVerified",
                    "scheduleCleanupVerified",
                    "taskCleanupVerified",
                    "sessionCleanupVerified",
                    "peerIdentityRemoved",
                    "peerAccountRemoved",
                )
            ):
                raise RuntimeError("Extension cleanup scope incomplete")
            if args.reviews_only and not all(
                receipt.get(k) is True
                for k in (
                    "reviewCleanupVerified",
                    "sessionCleanupVerified",
                    "taskCleanupVerified",
                    "scheduleCleanupVerified",
                    "peerIdentityRemoved",
                    "peerAccountRemoved",
                )
            ):
                raise RuntimeError("Review cleanup scope was incomplete")
            if args.owner_decisions_only and receipt.get("ownerCleanupVerified") is not True:
                raise RuntimeError("Scoped owner-decision cleanup was not verified")
            if args.coordination_only and receipt.get("coordinationCleanupVerified") is not True:
                raise RuntimeError("Scoped coordination cleanup was not verified")
            if (args.reports_only or args.report_recovery_only) and not all(
                receipt.get(key) is True
                for key in (
                    "reportCleanupVerified",
                    "sessionCleanupVerified",
                    "taskCleanupVerified",
                    "peerIdentityRemoved",
                    "peerAccountRemoved",
                )
            ):
                raise RuntimeError("Report cleanup scope incomplete")
            if args.lifecycle_only and not all(
                receipt.get(key) is True
                for key in (
                    "lifecycleCleanupVerified",
                    "organizationCleanupVerified",
                    "sessionCleanupVerified",
                    "peerIdentityRemoved",
                    "peerAccountRemoved",
                    "taskCleanupVerified",
                )
            ):
                raise RuntimeError("Employment lifecycle cleanup scope incomplete")
            if args.hr_only and receipt.get("sessionCleanupVerified") is not True:
                raise RuntimeError("HR application session cleanup was not verified")
            if receipt.get("status") != "cleaned" or not all(
                receipt.get(key)
                for key in (
                    "identityRemoved",
                    "bootstrapPreserved",
                    "grantsRevoked",
                    "accountRemoved",
                    "organizationCleanupVerified",
                    "calendarCleanupVerified",
                    "projectsCleanupVerified",
                    "membershipCleanupVerified",
                )
            ):
                raise RuntimeError(
                    "Scoped identity or administrator-grant cleanup was not verified"
                )
        if (
            not any(focuses)
            and sum(
                json.loads(path.read_text(encoding="utf-8")).get("ownerCleanupVerified") is True
                for path in created_receipts
            )
            != 14
        ):
            raise RuntimeError("Full lifecycle owner-decision cleanup scope was incomplete")
        if (
            not any(focuses)
            and sum(
                json.loads(path.read_text(encoding="utf-8")).get("taskCleanupVerified") is True
                for path in created_receipts
            )
            != 14
        ):
            raise RuntimeError("Full lifecycle task cleanup scope was incomplete")
        if (
            not any(focuses)
            and sum(
                json.loads(path.read_text(encoding="utf-8")).get("peerIdentityRemoved") is True
                and json.loads(path.read_text(encoding="utf-8")).get("peerAccountRemoved") is True
                for path in created_receipts
            )
            != 9
        ):
            raise RuntimeError("Full lifecycle third employee cleanup was incomplete")
        if (
            not any(focuses)
            and sum(
                json.loads(path.read_text(encoding="utf-8")).get("scheduleCleanupVerified") is True
                for path in created_receipts
            )
            != 14
        ):
            raise RuntimeError("Full lifecycle schedule cleanup scope was incomplete")
        if (
            not any(focuses)
            and sum(
                json.loads(path.read_text(encoding="utf-8")).get("reviewCleanupVerified") is True
                for path in created_receipts
            )
            != 14
        ):
            raise RuntimeError("Full lifecycle review cleanup scope was incomplete")
        if (
            not any(focuses)
            and sum(
                json.loads(p.read_text(encoding="utf-8")).get("extensionCleanupVerified") is True
                for p in created_receipts
            )
            != 14
        ):
            raise RuntimeError("Full lifecycle extension cleanup scope incomplete")
        if (
            not any(focuses)
            and sum(
                json.loads(path.read_text(encoding="utf-8")).get("lifecycleCleanupVerified") is True
                for path in created_receipts
            )
            != 1
        ):
            raise RuntimeError("Full employment lifecycle cleanup scope incomplete")
        if (
            not any(focuses)
            and sum(
                json.loads(path.read_text(encoding="utf-8")).get("reportCleanupVerified") is True
                for path in created_receipts
            )
            != 1
        ):
            raise RuntimeError("Full report cleanup scope incomplete")
        print(
            "Scoped disposable identity cleanup and bootstrap/grant preservation verified.",
            flush=True,
        )
    report = json.loads((ROOT / "apps/web/test-results/s1-acceptance.json").read_text())
    expected = (
        4
        if args.report_recovery_only
        else 7
        if args.reports_only
        else 6
        if args.lifecycle_only
        else 4
        if args.hr_only
        else 6
        if args.interactions_only
        else 4
        if args.execution_only
        else 7
        if args.auth_core_only
        else 6
        if args.employee_only
        else 7
        if args.extensions_only
        else 5
        if args.reviews_only
        else 4
        if args.tasks_only
        or args.scheduling_only
        or args.reviews_only
        or args.extensions_only
        or args.employee_only
        or args.execution_only
        or args.interactions_only
        else 5
        if args.owner_decisions_only
        else 4
        if args.coordination_only
        else 2
        if args.calendar_only
        else 3
        if args.membership_only
        else 1
        if (
            args.account_entry_only
            or args.admin_only
            or args.accounts_only
            or args.organization_only
            or args.projects_only
        )
        else (2 if args.recovery else 77)
    )
    if (
        code
        or report["status"] != "passed"
        or report["selected"] != expected
        or report["passed"] != expected
        or report["skipped"]
    ):
        raise RuntimeError("Acceptance failed or did not execute its full required scope")
    destination = ROOT / "test-results/reports/s1"
    destination.mkdir(parents=True, exist_ok=True)
    scope = (
        "report-recovery"
        if args.report_recovery_only
        else "role-reporting"
        if args.reports_only
        else "employment-lifecycle"
        if args.lifecycle_only
        else "hr-employment"
        if args.hr_only
        else "employee-interactions"
        if args.interactions_only
        else "employee-execution"
        if args.execution_only
        else "auth-core"
        if args.auth_core_only
        else "employee-workspace"
        if args.employee_only
        else "extensions"
        if args.extensions_only
        else "completion-reviews"
        if args.reviews_only
        else "task-scheduling"
        if args.scheduling_only
        else "task-breakdown"
        if args.tasks_only
        or args.scheduling_only
        or args.reviews_only
        or args.extensions_only
        or args.employee_only
        or args.execution_only
        or args.interactions_only
        else "owner-decisions"
        if args.owner_decisions_only
        else "coordination"
        if args.coordination_only
        else "membership"
        if args.membership_only
        else "projects"
        if args.projects_only
        else "calendar"
        if args.calendar_only
        else "organization"
        if args.organization_only
        else "accounts"
        if args.accounts_only
        else "admin"
        if args.admin_only
        else "account-entry"
        if args.account_entry_only
        else ("recovery" if args.recovery else "lifecycle")
    )
    (destination / f"{args.project}-{scope}.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print("S1 acceptance scope and zero-skip report verified.", flush=True)
    if args.recovery:
        print(
            "Verifying the complete credentialed lifecycle after service restoration.",
            flush=True,
        )
        subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--project", "desktop"],
            check=True,
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        print(
            "S1 acceptance or restoration failed. Private diagnostics omitted.",
            file=sys.stderr,
        )
        sys.exit(1)
