"""Operate only owner-approved Dailygo report resources; never alter legacy resources."""

import argparse
import importlib.util
import json
import os
import secrets
import sys
from pathlib import Path

from acceptance_builds import run as compose_process

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "calendar_operations", ROOT / "scripts/calendar-development.py"
)
calendar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calendar)
PRIVATE = ROOT / ".local/reporting/development.json"
ENABLED = ROOT / ".local/reporting/enabled"
REPORT_SERVICES = ("report-db", "report-broker", "jobs", "report-worker", "report-publisher")


def environment():
    if not PRIVATE.exists():
        PRIVATE.parent.mkdir(parents=True, exist_ok=True)
        with PRIVATE.open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    k: secrets.token_urlsafe(48)
                    for k in (
                        "REPORT_SOURCE_KEY",
                        "JOBS_SERVICE_KEY",
                        "JOBS_DATABASE_PASSWORD",
                        "JOBS_BROKER_PASSWORD",
                    )
                },
                stream,
            )
        if os.name != "nt":
            PRIVATE.chmod(0o600)
    return {**calendar.environment(), **json.loads(PRIVATE.read_text(encoding="utf-8"))}


def compose(*args, capture=False):
    files = (
        "compose.yaml",
        "compose.auth.yaml",
        "compose.account-entry.yaml",
        "compose.accounts.yaml",
        "compose.calendar.yaml",
        "compose.notifications.yaml",
        "compose.reporting.yaml",
    )
    return compose_process(
        [
            "docker",
            "compose",
            "--env-file",
            str(ROOT / ".local/auth/compose.defaults"),
            "--project-name",
            "taskspace-portals-development",
            *[part for name in files for part in ("-f", name)],
            *args,
        ],
        cwd=ROOT,
        env=environment(),
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "up", "status"))
    parser.add_argument("--apply-migration", action="store_true")
    args = parser.parse_args()
    if args.action == "status":
        return compose("ps").returncode
    calendar.preflight()
    if compose("config", "--quiet", capture=True).returncode:
        raise RuntimeError("Report configuration invalid")
    if args.action == "preflight":
        print("Private report services and separate data/queue ownership verified.")
        return 0
    if not args.apply_migration:
        raise RuntimeError("Explicit new-store migration approval required")
    for service in ("jobs", "people", "project-work", "gateway", "web"):
        if compose("build", service).returncode:
            return 1
    operations = (
        ("up", "-d", "--no-deps", "--wait", "--wait-timeout", "180", "report-db", "report-broker"),
        ("run", "--rm", "--no-deps", "jobs", "alembic", "upgrade", "head"),
        ("up", "-d", "--no-deps", "--wait", "--wait-timeout", "180", "people", "project-work"),
        (
            "up",
            "-d",
            "--no-deps",
            "--wait",
            "--wait-timeout",
            "180",
            "jobs",
            "report-worker",
            "report-publisher",
        ),
        ("up", "-d", "--no-deps", "--wait", "--wait-timeout", "180", "gateway", "web"),
    )
    for arguments in operations:
        if compose(*arguments).returncode:
            return 1
    ENABLED.write_text("S20 report runtime enabled\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        print("Report runtime operation failed; private diagnostics omitted.", file=sys.stderr)
        sys.exit(1)
