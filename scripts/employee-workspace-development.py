"""Apply approved employee portal changes to three services without a new migration."""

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
    parser.add_argument(
        "--service", action="append", choices=("project-work", "gateway", "web", "notifications")
    )
    args = parser.parse_args()
    services = tuple(
        dict.fromkeys(args.service or ("project-work", "notifications", "gateway", "web"))
    )
    if args.action == "status":
        return calendar.compose("ps").returncode
    calendar.preflight()
    if args.action == "preflight":
        return 0
    result = calendar.compose("exec", "-T", "project-work", "alembic", "current", capture=True)
    if result.returncode or result.stdout.strip() not in {
        "0010_coordination_responses (head)",
        "0011_project_handover (head)",
    }:
        raise RuntimeError("S17 schema prerequisite unavailable")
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
        print("Employee workspace update failed; private details omitted.", file=sys.stderr)
        sys.exit(1)
