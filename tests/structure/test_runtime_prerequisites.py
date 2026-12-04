"""Employee runtime prerequisites accept known heads and fail before mutations otherwise."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "employee_runtime", ROOT / "scripts/employee-workspace-development.py"
)
runtime = importlib.util.module_from_spec(spec)
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    spec.loader.exec_module(runtime)


class EmployeeRuntimePrerequisiteTests(unittest.TestCase):
    def invoke(self, output, returncode=0, build_returncode=0):
        def compose(*arguments, **kwargs):
            if arguments[0] == "exec":
                self.assertEqual(arguments, ("exec", "-T", "project-work", "alembic", "current"))
                self.assertEqual(kwargs, {"capture": True})
                return subprocess.CompletedProcess(arguments, returncode, stdout=output)
            return subprocess.CompletedProcess(
                arguments, build_returncode if arguments[0] == "build" else 0
            )

        return compose

    def test_known_schema_heads_reach_only_selected_service_updates(self):
        for revision in ("0010_coordination_responses", "0011_project_handover"):
            with self.subTest(revision=revision):
                with (
                    patch.object(sys, "argv", ["employee-workspace-development.py", "up"]),
                    patch.object(runtime.calendar, "preflight") as preflight,
                    patch.object(
                        runtime.calendar, "compose", side_effect=self.invoke(revision + " (head)\n")
                    ) as compose,
                ):
                    self.assertEqual(runtime.main(), 0)
                    preflight.assert_called_once_with()
                    self.assertEqual(
                        [c.args for c in compose.call_args_list if c.args[0] == "build"],
                        [("build", s) for s in ("project-work", "notifications", "gateway", "web")],
                    )
                    self.assertEqual(
                        compose.call_args_list[-1].args,
                        (
                            "up",
                            "-d",
                            "--no-deps",
                            "--wait",
                            "--wait-timeout",
                            "180",
                            "project-work",
                            "notifications",
                            "gateway",
                            "web",
                        ),
                    )

    def test_old_unknown_or_ambiguous_schema_stops_before_build(self):
        for output in (
            "0009_task_extensions (head)",
            "0012_unknown (head)",
            "",
            "prefix 0011_project_handover (head)",
            "0010_coordination_responses (head)\n0011_project_handover (head)",
        ):
            with self.subTest(output=output):
                with (
                    patch.object(sys, "argv", ["employee-workspace-development.py", "up"]),
                    patch.object(runtime.calendar, "preflight"),
                    patch.object(
                        runtime.calendar, "compose", side_effect=self.invoke(output)
                    ) as call,
                ):
                    with self.assertRaisesRegex(RuntimeError, "schema prerequisite"):
                        runtime.main()
                    self.assertEqual(call.call_count, 1)

    def test_failed_schema_command_is_rejected_even_with_supported_output(self):
        with (
            patch.object(sys, "argv", ["employee-workspace-development.py", "up"]),
            patch.object(runtime.calendar, "preflight"),
            patch.object(
                runtime.calendar,
                "compose",
                side_effect=self.invoke("0011_project_handover (head)", returncode=1),
            ) as call,
        ):
            with self.assertRaisesRegex(RuntimeError, "schema prerequisite"):
                runtime.main()
            self.assertEqual(call.call_count, 1)

    def test_failed_build_never_recreates_services(self):
        with (
            patch.object(sys, "argv", ["employee-workspace-development.py", "up"]),
            patch.object(runtime.calendar, "preflight"),
            patch.object(
                runtime.calendar,
                "compose",
                side_effect=self.invoke("0010_coordination_responses (head)", build_returncode=1),
            ) as call,
        ):
            self.assertEqual(runtime.main(), 1)
            self.assertEqual([c.args[0] for c in call.call_args_list], ["exec", "build"])


if __name__ == "__main__":
    unittest.main()
