"""Fail-closed role reporting/export source checks; no live runtime mutation."""

import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent


def main():
    report = ROOT / "test-results/reports/s20/source.xml"
    report.parent.mkdir(parents=True, exist_ok=True)
    files = (
        "tests/reporting",
        "tests/projects/test_reporting.py",
        "tests/projects/test_reporting_api.py",
        "tests/account_entry/test_employment_reporting.py",
        "tests/account_entry/test_report_delegation_api.py",
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", *files, "-q", "--junitxml", str(report)], cwd=ROOT
    )
    if result.returncode:
        return result.returncode
    totals = {k: 0 for k in ("tests", "failures", "errors", "skipped")}
    for suite in ElementTree.parse(report).getroot().iter("testsuite"):
        for key in totals:
            totals[key] += int(suite.get(key, "0"))
    if totals["tests"] < 55 or any(totals[k] for k in ("failures", "errors", "skipped")):
        raise RuntimeError("Report source scope incomplete")
    print(f"Report source scope verified: {totals['tests']} passed; zero skips.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
