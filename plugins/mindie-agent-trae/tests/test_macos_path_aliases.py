"""Directory-alias simulations; these tests do not require a macOS host."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_trae_host import ROOT, load
import test_trae_host as frozen_tests
import test_review_regressions as frozen_review


class MacOSPathAliasTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.fixture = Path(self.temporary.name).resolve()
        physical_var = self.fixture / "private/var"
        physical_var.mkdir(parents=True)
        alias_var = self.fixture / "var"
        alias_var.symlink_to(physical_var, target_is_directory=True)
        self.workspace = physical_var / "workspace"
        self.workspace.mkdir()
        self.alias_workspace = alias_var / "workspace"
        self.python = self.make_python(self.workspace / ".venv/bin/python")
        self.profile = self.workspace / "profile.json"
        self.carrier = load("materialize")

    def make_python(self, path):
        path.parent.mkdir(parents=True)
        path.symlink_to(Path(sys.executable).resolve())
        return path

    def write_profile(self, python, **fields):
        self.profile.write_text(json.dumps({"python": str(python), **fields}))

    def materialize(self, output, python=None, workspace=None):
        return self.carrier.materialize(
            workspace or self.workspace, self.profile, python or self.python, output
        )

    def test_alias_spellings_accept_the_same_venv_and_preserve_selected_path(self):
        alias_python = self.alias_workspace / ".venv/bin/python"
        cases = [(alias_python, alias_python), (self.python, alias_python), (alias_python, self.python)]
        for index, (selected, configured) in enumerate(cases):
            with self.subTest(selected=str(selected), configured=str(configured)):
                self.write_profile(configured)
                output = self.alias_workspace / f"plugin-{index}"
                binding = self.materialize(output, selected, self.alias_workspace)
                servers = json.loads((output / ".mcp.json").read_text())["mcpServers"]
                self.assertEqual(binding["python"], str(selected))
                self.assertEqual(Path(binding["python"]).parent.resolve() / selected.name, self.python)
                self.assertEqual(binding["plugin_path"], str(output.resolve()))
                self.assertNotEqual(Path(binding["python"]), self.python.resolve())
                for server in servers.values():
                    self.assertEqual(server["command"], str(selected))

    def test_original_materialization_contract_accepts_aliased_temporary_directory(self):
        alias = self.alias_workspace

        class AliasedTemporaryDirectory:
            def __enter__(self):
                return str(alias)

            def __exit__(self, *args):
                return False

        case = frozen_tests.CarrierTests("test_materialized_plugin_reuses_formal_entry_and_skill")
        result = unittest.TestResult()
        with patch.object(frozen_tests.tempfile, "TemporaryDirectory", AliasedTemporaryDirectory):
            case.run(result)
        self.assertTrue(result.wasSuccessful(), str(result.failures + result.errors))

    def test_physical_venv_leaf_may_point_to_system_python_outside_workspace(self):
        self.write_profile(self.python)
        binding = self.materialize(self.workspace / "plugin")
        self.assertEqual(binding["python"], str(self.python))
        self.assertFalse(self.python.resolve().is_relative_to(self.workspace))

    def test_distinct_venvs_sharing_system_python_remain_a_profile_mismatch(self):
        other = self.make_python(self.workspace / ".other-venv/bin/python")
        self.assertEqual(other.resolve(), self.python.resolve())
        self.write_profile(other)
        output = self.workspace / "plugin"
        with self.assertRaisesRegex(ValueError, "profile Python"):
            self.materialize(output)
        self.assertFalse(output.exists())

    def test_external_interpreter_parent_is_rejected_before_output_creation(self):
        external = self.make_python(self.fixture / "outside/runtime/bin/python")
        (self.workspace / "external-runtime").symlink_to(external.parent.parent, target_is_directory=True)
        selected = self.workspace / "external-runtime/bin/python"
        self.write_profile(selected)
        output = self.workspace / "plugin"
        with self.assertRaisesRegex(ValueError, "runtime Python.*workspace"):
            self.materialize(output, selected)
        self.assertFalse(output.exists())

    def test_formal_scripts_directory_alias_is_accepted(self):
        alias = self.fixture / "source-alias"
        alias.symlink_to(self.carrier.SOURCE_ROOT, target_is_directory=True)
        self.write_profile(self.python, runtime_scripts=str(alias / "plugins/mindie-agent/scripts"))
        binding = self.materialize(self.workspace / "plugin")
        self.assertEqual(binding["formal_base_revision"], self.carrier.PINNED_REVISION)

    def test_different_formal_scripts_directory_is_rejected(self):
        self.write_profile(self.python, runtime_scripts=str(self.workspace))
        output = self.workspace / "plugin"
        with self.assertRaisesRegex(ValueError, "runtime_scripts"):
            self.materialize(output)
        self.assertFalse(output.exists())

    def load_installer(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            return load("install")

    def make_binding(self, binding_path):
        plugin = self.workspace / "plugin"
        plugin.mkdir()
        (plugin / "binding.json").write_text(json.dumps({"host_kind": "traecli", "plugin_path": str(binding_path)}))
        return plugin

    def test_aliased_plugin_binding_preserves_verified_home_spellings(self):
        plugin = self.make_binding(self.alias_workspace / "plugin")
        installer = self.load_installer()
        argv = ["install.py", "--workspace", str(self.alias_workspace), "--plugin", str(plugin)]
        with patch.object(sys, "argv", argv), patch.object(installer.subprocess, "run") as run:
            installer.main()
            self.assertEqual(run.call_count, 3)
            for call in run.call_args_list:
                env = call.kwargs["env"]
                self.assertEqual(env["TRAE_HOME"], str(self.alias_workspace / ".trae"))
                self.assertEqual(env["TRAECLI_HOME"], str(self.alias_workspace / ".trae/cli"))
                self.assertTrue(Path(env["TRAECLI_HOME"]).resolve().is_relative_to(self.workspace))

    def test_original_external_cli_home_contract_under_aliased_temporary_directory(self):
        alias = self.alias_workspace

        class AliasedTemporaryDirectory:
            def __enter__(self):
                return str(alias)

            def __exit__(self, *args):
                return False

        case = frozen_review.ReviewRegressions("test_installer_rejects_cli_home_symlink_outside_workspace")
        result = unittest.TestResult()
        with patch.object(frozen_review.tempfile, "TemporaryDirectory", AliasedTemporaryDirectory):
            case.run(result)
        self.assertTrue(result.wasSuccessful(), str(result.failures + result.errors))

    def test_real_external_cli_home_symlink_is_rejected_under_workspace_alias(self):
        plugin = self.make_binding(self.workspace / "plugin")
        outside = self.fixture / "outside"
        outside.mkdir()
        (self.workspace / ".trae").mkdir()
        (self.workspace / ".trae/cli").symlink_to(outside, target_is_directory=True)
        installer = self.load_installer()
        argv = ["install.py", "--workspace", str(self.alias_workspace), "--plugin", str(plugin)]
        with patch.object(sys, "argv", argv), patch.object(installer.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "TRAE CLI home.*workspace"):
                installer.main()
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
