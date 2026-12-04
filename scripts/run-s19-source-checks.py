"""Fail-closed S19 source contracts; no live services, accounts or migrations."""

import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent


def main():
    report = ROOT / "test-results/reports/s19/source.xml"
    report.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/account_entry/test_lifecycle.py",
            "tests/account_entry/test_lifecycle_api.py",
            "tests/account_entry/test_lifecycle_cleanup.py",
            "tests/account_entry/test_work_reference.py",
            "tests/account_entry/test_lifecycle_migration.py",
            "tests/projects/test_handover.py",
            "tests/projects/test_handover_api.py",
            "tests/projects/test_handover_migration.py",
            "-q",
            "--junitxml",
            str(report),
        ],
        cwd=ROOT,
    )
    if result.returncode:
        return result.returncode
    totals = {key: 0 for key in ("tests", "failures", "errors", "skipped")}
    for suite in ElementTree.parse(report).getroot().iter("testsuite"):
        for key in totals:
            totals[key] += int(suite.get(key, "0"))
    if totals["tests"] < 51 or any(totals[key] for key in ("failures", "errors", "skipped")):
        raise RuntimeError("Employment lifecycle source scope incomplete")
    print(f"Employment lifecycle source scope verified: {totals['tests']} passed, zero skips.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
