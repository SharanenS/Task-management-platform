"""Full-stack account verification keeps its exact owned-service boundary."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(
    "service,owned,allowed",
    [
        ("notifications", True, True),
        ("unexpected-service", True, False),
        ("unexpected-service", False, True),
    ],
)
def test_account_verifier_accepts_only_known_owned_services(monkeypatch, service, owned, allowed):
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location(
        "verification_probe", root / "scripts/verify-account-entry-postgres.py"
    )
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    account = wrapper.module.account
    item = {
        "Labels": "com.docker.compose.project="
        + (account.PROJECT if owned else "unrelated-project")
        + ",com.docker.compose.service="
        + service,
        "Ports": "",
    }
    monkeypatch.setattr(account, "compose", lambda *a, **k: SimpleNamespace(returncode=0))
    monkeypatch.setattr(
        account.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(stdout=json.dumps(item), returncode=0),
    )

    class Socket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def bind(self, address):
            pass

    monkeypatch.setattr(account.socket, "socket", lambda: Socket())
    monkeypatch.setattr(wrapper.module, "preflight", account.preflight)
    if allowed:
        wrapper.preflight()
    else:
        with pytest.raises(RuntimeError, match="Unexpected portal service"):
            wrapper.preflight()
