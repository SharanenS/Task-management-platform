"""Run the approved scoped report store concurrency probe without real account changes."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "report_operations", ROOT / "scripts/reporting-development.py"
)
reporting = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reporting)


def main():
    result = reporting.compose(
        "exec",
        "-T",
        "jobs",
        "python",
        "-c",
        (ROOT / "tests/reporting/postgres_check.py").read_text(encoding="utf-8"),
        capture=True,
    )
    if result.returncode:
        print(
            "Report PostgreSQL verification failed; private diagnostics omitted.", file=sys.stderr
        )
        return 1
    print(result.stdout.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
