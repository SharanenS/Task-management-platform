from people.models import Account
from sqlalchemy import select
from test_api import boundary as boundary
from test_hr_api import set_role


def test_worker_delegation_is_separate_from_browser_and_gateway_credentials(boundary, monkeypatch):
    people, _, sessions, identity = boundary
    monkeypatch.setenv("REPORT_SOURCE_KEY", "r" * 43)
    set_role(sessions, identity, "HR")
    body = {"issuer": identity.issuer, "subject": identity.subject}
    for headers in [
        {},
        {"Authorization": "Bearer valid-provider-token"},
        {"X-Service-Key": "p" * 43},
    ]:
        assert (
            people.post("/internal/reports/employment", headers=headers, json=body).status_code
            == 401
        )
    headers = {"X-Report-Source-Key": "r" * 43}
    report = people.post("/internal/reports/employment", headers=headers, json=body)
    assert report.status_code == 200 and report.json()["scope"] == "EMPLOYMENT"
    for extra in [{"role": "ADMIN"}, {"issuer": "https://other.example"}]:
        assert (
            people.post(
                "/internal/reports/employment", headers=headers, json={**body, **extra}
            ).status_code
            == 401
        )
    set_role(sessions, identity, "EMPLOYEE")
    assert (
        people.post("/internal/reports/employment", headers=headers, json=body).status_code == 403
    )
    with sessions() as s, s.begin():
        row = s.scalar(select(Account).where(Account.subject == identity.subject))
        row.active = False
    assert people.post("/internal/reports/actor", headers=headers, json=body).status_code == 403
