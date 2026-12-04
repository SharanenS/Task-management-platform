"""Regression checks for source isolation and fail-closed CI path handling."""

from __future__ import annotations

import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("structure", ROOT / "scripts/check_structure.py")
assert spec and spec.loader
structure = importlib.util.module_from_spec(spec)
spec.loader.exec_module(structure)


class RepositoryStructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory(prefix="taskspace-structure-")
        self.addCleanup(self.directory.cleanup)
        self.fixture = Path(self.directory.name)
        for name in structure.REQUIRED_FILES:
            destination = self.fixture / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, destination)

    def test_authentication_matrix_cannot_omit_a_suite(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "suite: [desktop, tablet, mobile, recovery]",
                "suite: [desktop, tablet, mobile]",
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S1 independent" in e for e in structure.check_repository(self.fixture))
        )

    def test_authentication_matrix_cannot_cancel_other_suites(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace("fail-fast: false", "fail-fast: true"),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S1 independent" in e for e in structure.check_repository(self.fixture))
        )

    def test_authentication_gate_cannot_ignore_suite_failures(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                'if [ "$SUITES_RESULT" != "success" ]; then',
                'if [ "$SUITES_RESULT" = "failure" ]; then',
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S1 independent" in e for e in structure.check_repository(self.fixture))
        )

    def test_interactions_source_and_browser_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/employee-interactions.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/run-s17-source-checks.py", "echo omitted"
            ),
            encoding="utf-8",
        )
        errors = structure.check_repository(self.fixture)
        self.assertTrue(any("S17 employee interactions browser" in e for e in errors))
        self.assertTrue(any("S17 employee interactions source" in e for e in errors))

    def test_execution_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/employee-execution.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S16 employee execution browser" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_execution_source_gate_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/run-s16-source-checks.py", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S16 employee execution source" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_employee_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/employee-workspace.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S15 employee browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_employee_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/employee-workspace-development.py up", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S15 employee source/runtime" in e for e in structure.check_repository(self.fixture)
            )
        )

    def test_extension_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/extensions.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S14 extension browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_extension_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/extension-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S14 extension source/runtime" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_review_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/completion-reviews.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S13 review browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_review_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/review-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S13 review source/runtime" in e for e in structure.check_repository(self.fixture))
        )

    def test_scheduling_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/task-scheduling.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S12 scheduling browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_scheduling_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/scheduling-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S12 scheduling source/runtime" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_task_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/task-breakdown.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S11 task browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_task_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/task-breakdown-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S11 task source/runtime" in e for e in structure.check_repository(self.fixture))
        )

    def test_owner_decision_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/owner-decisions.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S10 owner-decision browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_owner_decision_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/owner-decisions-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S10 owner-decision source/runtime" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_coordination_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/project-coordination.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S9 coordination browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_coordination_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/coordination-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S9 coordination source/runtime" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_membership_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/project-membership.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S8 membership browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_membership_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/membership-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S8 membership source/runtime" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_project_acceptance_cannot_be_omitted(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/manager-projects.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S7 project browser" in e for e in structure.check_repository(self.fixture))
        )

    def test_calendar_acceptance_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/calendar-development.py up --apply-migration", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(any("S6 calendar" in e for e in structure.check_repository(self.fixture)))

    def test_missing_authentication_ci_gate_is_rejected(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text().replace("needs.s1-authentication.result", "needs.omitted.result")
        )
        self.assertTrue(
            any("S1 authentication CI gate" in e for e in structure.check_repository(self.fixture))
        )

    def test_missing_account_entry_ci_gate_is_rejected(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text().replace("needs.s2-account-entry.result", "needs.omitted.result")
        )
        self.assertTrue(
            any("S2 account-entry CI gate" in e for e in structure.check_repository(self.fixture))
        )

    def test_initial_administrator_ci_acceptance_cannot_be_removed(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text().replace(
                "python scripts/initial-admin.py --verify --expect-created", "echo omitted"
            )
        )
        self.assertTrue(
            any(
                "S3 initial administrator CI" in e for e in structure.check_repository(self.fixture)
            )
        )

    def test_current_repository_has_valid_boundaries(self) -> None:
        self.assertEqual(structure.check_repository(ROOT), [])

    def test_legacy_import_is_rejected(self) -> None:
        page = self.fixture / "apps/web/src/app/page.tsx"
        page.write_text('import OldShell from "../../../../../legacy/frontend/src/shell";')
        self.assertTrue(
            any("imports legacy" in e for e in structure.check_repository(self.fixture))
        )

    def test_external_relative_import_is_rejected(self) -> None:
        page = self.fixture / "apps/web/src/app/page.tsx"
        page.write_text('import Secret from "../../../../../../outside";')
        self.assertTrue(any("escapes" in e for e in structure.check_repository(self.fixture)))

    def test_legacy_source_cannot_reappear_at_root(self) -> None:
        (self.fixture / "frontend").mkdir()
        self.assertTrue(
            any("outside legacy" in e for e in structure.check_repository(self.fixture))
        )

    def test_new_workers_are_not_silently_added_in_s0(self) -> None:
        compose = self.fixture / "compose.yaml"
        compose.write_text(compose.read_text() + "  worker:\n    image: unused\n")
        self.assertTrue(
            any("only the new web" in e for e in structure.check_repository(self.fixture))
        )

    def test_replacement_cannot_attach_existing_persistent_data(self) -> None:
        compose = self.fixture / "compose.yaml"
        compose.write_text(compose.read_text() + "volumes:\n  old_data:\n")
        self.assertTrue(
            any("persistent data" in e for e in structure.check_repository(self.fixture))
        )

    def test_dependency_ranges_are_rejected(self) -> None:
        package = self.fixture / "apps/web/package.json"
        data = json.loads(package.read_text())
        data["dependencies"]["next"] = "^16.4.3"
        package.write_text(json.dumps(data))
        self.assertTrue(
            any("exactly pinned" in e for e in structure.check_repository(self.fixture))
        )

    def test_missing_cache_paths_are_rejected(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text().replace("legacy/frontend/package-lock.json", "missing/package-lock.json")
        )
        self.assertTrue(any("cache path" in e for e in structure.check_repository(self.fixture)))

    def test_removed_legacy_ci_gate_is_rejected(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(ci.read_text().replace("  schema-and-codegen:", "  removed-schema:"))
        self.assertTrue(
            any("schema-and-codegen" in e for e in structure.check_repository(self.fixture))
        )

    def test_legacy_recovery_tools_reject_both_development_stacks(self) -> None:
        module_spec = importlib.util.spec_from_file_location(
            "legacy_isolation", ROOT / "legacy/scripts/isolated_test_env.py"
        )
        assert module_spec and module_spec.loader
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        for name in ("enterprise-task-platform-phase2", "taskspace-portals-development"):
            with self.assertRaises(ValueError):
                module.validate_project_name(name)
        module.validate_project_name("taskspace-ci-s0-owned-test")

    def test_missing_legacy_source_fails(self) -> None:
        (self.fixture / "legacy/gateway/requirements.lock").unlink()
        self.assertTrue(
            any("Required source" in e for e in structure.check_repository(self.fixture))
        )

    def test_account_management_runtime_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/account-management-development.py up --apply-migration", "omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "S4 account management runtime" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_non_email_authentication_scope_cannot_expand_into_email_cases(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                "nonce mismatch rejects|S2 current account status|S3 administrator workspace",
                "S4 account creation",
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("Non-email authentication" in e for e in structure.check_repository(self.fixture))
        )

    def test_real_email_guard_cannot_be_removed(self) -> None:
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                "assert_capture_delivery()", "omitted_guard()"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any(
                "Gmail-safe browser acceptance" in e
                for e in structure.check_repository(self.fixture)
            )
        )

    def test_employment_lifecycle_checks_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/run-s19-source-checks.py", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(
            any("S19 employment lifecycle" in e for e in structure.check_repository(self.fixture))
        )

    def test_hr_checks_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/run-s18-source-checks.py", "echo omitted"
            ),
            encoding="utf-8",
        )
        self.assertTrue(any("S18 HR" in e for e in structure.check_repository(self.fixture)))

    def test_reporting_checks_cannot_be_omitted(self) -> None:
        ci = self.fixture / ".github/workflows/ci.yml"
        ci.write_text(
            ci.read_text(encoding="utf-8").replace(
                "python scripts/run-s20-source-checks.py", "echo omitted"
            ),
            encoding="utf-8",
        )
        runner = self.fixture / "scripts/run-s1-acceptance.py"
        runner.write_text(
            runner.read_text(encoding="utf-8").replace(
                'specs.append("tests/e2e/role-reporting.spec.ts")', "pass"
            ),
            encoding="utf-8",
        )
        errors = structure.check_repository(self.fixture)
        self.assertTrue(any("S20 role reporting checks" in e for e in errors))
        self.assertTrue(any("S20 role reporting browser" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
