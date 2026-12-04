"""CI image reuse must invalidate changed sources/images and never cache a failed build."""

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "acceptance_builds", ROOT / "scripts/acceptance_builds.py"
)
builds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builds)


class AcceptanceBuildTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.source = self.root / "services/work/Dockerfile"
        self.source.parent.mkdir(parents=True)
        self.source.write_text("FROM pinned\n", encoding="utf-8")
        self.command = ["docker", "compose", "build", "work"]
        self.options = {
            "cwd": self.root,
            "env": {
                "GITHUB_ACTIONS": "true",
                "TASKSPACE_CI_BUILD_ONCE": "1",
            },
        }
        self.image = "sha256:first"
        self.code = 0
        self.executions = 0
        self.config = {
            "name": "test",
            "services": {
                "work": {
                    "build": {"context": str(self.source.parent)},
                    "image": "test-work",
                }
            },
        }
        self.addCleanup(patch.stopall)
        patch.object(
            builds.subprocess, "check_output", return_value=b"services/work/Dockerfile\0"
        ).start()
        patch.object(builds.subprocess, "run", side_effect=self.process).start()

    def process(self, command, **options):
        if "config" in command:
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps(self.config))
        if "inspect" in command:
            return subprocess.CompletedProcess(command, 0, stdout=self.image)
        self.executions += 1
        return subprocess.CompletedProcess(command, self.code)

    def invoke(self):
        return builds.run(self.command, **self.options)

    def test_exact_successful_source_and_image_build_only_once(self):
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(self.executions, 1)

    def test_changed_source_rebuilds(self):
        self.invoke()
        self.source.write_text("FROM changed\n", encoding="utf-8")
        self.invoke()
        self.assertEqual(self.executions, 2)

    def test_replaced_image_rebuilds(self):
        self.invoke()
        self.image = "sha256:changed"
        self.invoke()
        self.assertEqual(self.executions, 2)

    def test_changed_build_options_rebuild(self):
        self.invoke()
        self.config["services"]["work"]["build"]["target"] = "changed"
        self.invoke()
        self.assertEqual(self.executions, 2)

    def test_failed_build_is_not_cached(self):
        self.code = 1
        self.assertEqual(self.invoke().returncode, 1)
        self.code = 0
        self.invoke()
        self.assertEqual(self.executions, 2)

    def test_local_operations_never_reuse_ci_cache(self):
        self.options["env"].pop("GITHUB_ACTIONS")
        self.invoke()
        self.invoke()
        self.assertEqual(self.executions, 2)

    def test_up_readiness_and_migrations_are_never_cached(self):
        for arguments in (["up", "--wait", "work"], ["exec", "work", "alembic", "upgrade", "head"]):
            command = ["docker", "compose", *arguments]
            builds.run(command, **self.options)
            builds.run(command, **self.options)
        self.assertEqual(self.executions, 4)

    def test_outside_checkout_context_is_rejected_before_build(self):
        self.config["services"]["work"]["build"]["context"] = str(self.root.parent)
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertEqual(self.executions, 0)
