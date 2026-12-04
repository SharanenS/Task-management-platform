"""Apply approved HR portal changes to three services without a new migration."""

import argparse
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "up", "status"))
    parser.add_argument("--service", action="append", choices=("people", "gateway", "web"))
    args = parser.parse_args()
    services = tuple(dict.fromkeys(args.service or ("people", "gateway", "web")))
    if args.action == "status":
        return calendar.compose("ps").returncode
    calendar.preflight()
    if args.action == "preflight":
        return 0
    result = calendar.compose("exec", "-T", "people", "alembic", "current", capture=True)
    if result.returncode or not any(
        revision + " (head)" in result.stdout
        for revision in ("0004_company_structure", "0005_employment_lifecycle")
    ):
        raise RuntimeError("S18 people schema prerequisite unavailable")
    for service in services:
        if calendar.compose("build", service).returncode:
            return 1
    return calendar.compose(
        "up", "-d", "--no-deps", "--wait", "--wait-timeout", "180", *services
    ).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        print("HR workspace update failed; private details omitted.", file=sys.stderr)
        sys.exit(1)
