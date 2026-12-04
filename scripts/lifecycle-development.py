"""Apply owner-approved S19 additive migrations and targeted service updates."""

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
    parser.add_argument("--apply-migration", action="store_true")
    args = parser.parse_args()
    if args.action == "status":
        return calendar.compose("ps").returncode
    calendar.preflight()
    if args.action == "preflight":
        return 0
    if not args.apply_migration:
        raise RuntimeError("Explicit migration approval required")
    services = ("people", "project-work", "gateway", "web")
    for service in services:
        if calendar.compose("build", service).returncode:
            return 1
    for service in ("people", "project-work"):
        if calendar.compose(
            "run", "--rm", "--no-deps", service, "alembic", "upgrade", "head"
        ).returncode:
            return 1
    return calendar.compose(
        "up", "-d", "--no-deps", "--wait", "--wait-timeout", "180", *services
    ).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        print("Employment lifecycle update failed; private diagnostics omitted.", file=sys.stderr)
        sys.exit(1)
