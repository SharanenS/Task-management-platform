import json

import pytest
from people.access import AccessDenied
from people.models import EmployeeProfile
from people.reporting import EmploymentReporting
from test_access import provision
from test_access import sessions as sessions


def test_employment_counts_include_unlinked_directory_records_without_accounts(sessions):
    with sessions() as s:
        hr = provision(s, role="HR")
        s.add(EmployeeProfile(issuer=hr.issuer, display_name="Directory only", active=False))
        s.commit()
    report = EmploymentReporting(sessions).snapshot(hr)
    assert [r["value"] for r in report["metrics"]] == [2, 1, 1]
    assert sum(r["value"] for r in report["distribution"]) == 1
    assert report["columns"] == ["Employee", "Department", "Employment status"]
    serialized = json.dumps(report)
    for key in ["account_id", "subject", "email", "password", "grants"]:
        assert key not in serialized


@pytest.mark.parametrize("role", ["MANAGER", "EMPLOYEE"])
def test_employment_report_rejects_non_hr_company_roles(sessions, role):
    with sessions() as s:
        identity = provision(s, role=role)
    with pytest.raises(AccessDenied):
        EmploymentReporting(sessions).snapshot(identity)
