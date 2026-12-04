"""The retained account probe recognizes exactly the added report resource names."""

import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "account_probe", ROOT / "scripts/verify-account-entry-postgres.py"
)
probe = importlib.util.module_from_spec(spec)
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    spec.loader.exec_module(probe)


class ReportRuntimePreflightTests(unittest.TestCase):
    def test_full_account_probe_keeps_exact_service_allowlist(self):
        before = set(probe.module.account.SERVICES)
        with (
            patch.object(probe.module.account, "SERVICES", before.copy()),
            patch.object(probe.module, "preflight") as guarded_preflight,
        ):
            probe.preflight()
            self.assertEqual(
                probe.module.account.SERVICES - before,
                {
                    "project-work",
                    "project-work-db",
                    "notifications",
                    "jobs",
                    "report-db",
                    "report-broker",
                    "report-worker",
                    "report-publisher",
                }
                - before,
            )
            self.assertNotIn("unrelated-service", probe.module.account.SERVICES)
            guarded_preflight.assert_called_once_with()
