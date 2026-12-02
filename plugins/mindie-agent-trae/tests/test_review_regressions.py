"""Regression cases identified by the independent carrier review."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

from test_trae_host import ROOT, load


class ReviewRegressions(unittest.TestCase):
    def test_unknown_null_item_remains_in_native_trace(self):
        trace = load("trace")
        events = [
            {"type": "thread.started", "thread_id": "review-session"},
            {"type": "unknown.native.event", "item": None, "payload": {"keep": True}},
            {"type": "item.completed", "item": {"type": "mcp_tool_call", "id": "observed"}},
            {"type": "turn.completed"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "raw.jsonl"
            raw.write_text("".join(json.dumps(event) + "\n" for event in events))
            report = trace.adapt(raw, Path(directory) / "adapted")
            preserved = [json.loads(line) for line in Path(report["events_path"]).read_text().splitlines()]
            self.assertEqual(preserved, events)
            self.assertEqual(report["native_mcp_items"], 1)
            self.assertTrue((Path(directory) / "adapted/trace-provenance.json").is_file())

    def assert_extra_skill_rejected(self, ignored):
        carrier = load("materialize")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", str(root), "-c", "user.name=Carrier Review", "-c",
                     "user.email=carrier-review@example.invalid", *args], text=True,
                ).strip()

            git("init", "-q")
            skill = root / "plugins/mindie-agent/skills/mindie-agent/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("# pinned skill\n")
            if ignored:
                (root / ".gitignore").write_text("unreviewed.md\n")
            git("add", ".")
            git("commit", "-qm", "pinned formal tree")
            base = git("rev-parse", "HEAD")
            (skill.parent / "unreviewed.md").write_text("# unpinned skill material\n")
            with self.assertRaisesRegex(ValueError, "formal plugin.*untracked|formal skill.*ignored"):
                carrier.verify_formal_source(root, base)

    def test_untracked_formal_skill_cannot_enter_materialized_plugin(self):
        self.assert_extra_skill_rejected(ignored=False)

    def test_ignored_formal_skill_cannot_enter_materialized_plugin(self):
        self.assert_extra_skill_rejected(ignored=True)

    def test_installer_rejects_cli_home_symlink_outside_workspace(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            installer = load("install")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / "workspace"
            workspace.mkdir()
            outside = Path(directory) / "outside"
            outside.mkdir()
            trae_home = workspace / ".trae"
            trae_home.mkdir()
            (trae_home / "cli").symlink_to(outside, target_is_directory=True)
            plugin = workspace / "plugin"
            plugin.mkdir()
            (plugin / "binding.json").write_text(json.dumps({"host_kind": "traecli", "plugin_path": str(plugin)}))
            argv = ["install.py", "--workspace", str(workspace), "--plugin", str(plugin)]
            with patch.object(sys, "argv", argv), patch.object(installer.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "TRAE CLI home.*workspace"):
                    installer.main()
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
