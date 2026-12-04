"""Run approved synthetic PostgreSQL probes without touching real identities."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "calendar_operations", ROOT / "scripts/calendar-development.py"
)
calendar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calendar)


def main():
    for service, path in [
        ("people", "tests/account_entry/postgres_lifecycle_check.py"),
        ("project-work", "tests/projects/handover_postgres_check.py"),
    ]:
        result = calendar.compose(
            "exec",
            "-T",
            service,
            "python",
            "-c",
            (ROOT / path).read_text(encoding="utf-8"),
            capture=True,
        )
        if result.returncode:
            print(
                "Employment PostgreSQL verification failed for "
                + service
                + "; private diagnostics omitted.",
                file=sys.stderr,
            )
            return 1
        print(result.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
