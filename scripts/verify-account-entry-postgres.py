"""Run only a rollback-scoped verification in the owned S2 people service."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "account_entry", ROOT / "scripts/account-management-development.py"
)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def preflight():
    # The account probe also runs after the complete S20 stack is started.
    module.account.SERVICES.update(
        {
            "project-work",
            "project-work-db",
            "notifications",
            "jobs",
            "report-db",
            "report-broker",
            "report-worker",
            "report-publisher",
        }
    )
    module.preflight()


if __name__ == "__main__":
    preflight()
    result = module.compose(
        "exec",
        "-T",
        "people",
        "python",
        "-c",
        (ROOT / "tests/account_entry/postgres_check.py").read_text(encoding="utf-8"),
        capture=True,
    )
    if result.returncode:
        print(
            "Scoped PostgreSQL verification failed. Private diagnostics omitted.", file=sys.stderr
        )
        sys.exit(1)
    print("PostgreSQL schema constraints and scoped rollback verified.")
    concurrency = module.compose(
        "exec",
        "-T",
        "people",
        "python",
        "-c",
        (ROOT / "tests/account_entry/postgres_management_check.py").read_text(encoding="utf-8"),
        capture=True,
    )
    if concurrency.returncode:
        print(
            "Scoped account concurrency verification failed; private details omitted.",
            file=sys.stderr,
        )
        sys.exit(1)
    print("Account concurrency, last-administrator preservation and owned probe cleanup verified.")

    organization = module.compose(
        "exec",
        "-T",
        "people",
        "python",
        "-c",
        (ROOT / "tests/account_entry/postgres_organization_check.py").read_text(encoding="utf-8"),
        capture=True,
    )
    if organization.returncode:
        print(
            "Reporting concurrency or owned cleanup failed; private details omitted.",
            file=sys.stderr,
        )
        sys.exit(1)
    print("Reporting-cycle concurrency, unchanged roles and exact probe cleanup verified.")
