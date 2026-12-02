"""Independent stdlib tests for the TRAE carrier and native event preservation."""

import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CarrierTests(unittest.TestCase):
    def test_materialized_plugin_reuses_formal_entry_and_skill(self):
        carrier = load("materialize")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            python = workspace / "runtime/bin/python"
            python.parent.mkdir(parents=True)
            python.touch()
            profile = workspace / "profile.json"
            profile.write_text(json.dumps({"python": str(python)}))
            output = workspace / "plugin"
            result = carrier.materialize(workspace, profile, python, output)
            servers = json.loads((output / ".mcp.json").read_text())["mcpServers"]
            for name, role in (("mindie-tools", "tools-mcp"), ("mindie-remote-dev", "remote-mcp")):
                server = servers[name]
                self.assertEqual(server["command"], str(python))
                self.assertEqual(server["args"][-1], role)
                self.assertIn("hook_launcher.py", server["args"][1])
                self.assertEqual(server["env"]["MINDIE_AGENT_CONFIG"], str(profile))
                self.assertTrue(Path(server["env"]["PLUGIN_ROOT"]).is_relative_to(carrier.SOURCE_ROOT))
                self.assertTrue(Path(server["env"]["PLUGIN_DATA"]).is_relative_to(workspace))
            canonical = carrier.SOURCE_ROOT / "plugins/mindie-agent/skills/mindie-agent/SKILL.md"
            self.assertEqual((output / "skills/mindie-agent/SKILL.md").read_bytes(), canonical.read_bytes())
            self.assertFalse((output / "hooks").exists())
            self.assertEqual(result["host_kind"], "traecli")
            self.assertEqual(result["formal_base_revision"], carrier.PINNED_REVISION)
            self.assertEqual(servers["mindie-tools"]["env"]["DBUS_SESSION_BUS_ADDRESS"], "")
            self.assertTrue(Path(servers["mindie-tools"]["env"]["XDG_RUNTIME_DIR"]).is_dir())

    def test_carrier_commit_can_advance_but_formal_changes_are_rejected(self):
        carrier = load("materialize")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", str(root), "-c", "user.name=Carrier Test", "-c",
                     "user.email=carrier-test@example.invalid", *args],
                    text=True,
                ).strip()

            git("init", "-q")
            formal = root / "plugins/mindie-agent/entry.py"
            formal.parent.mkdir(parents=True)
            formal.write_text("# formal source\n")
            git("add", ".")
            git("commit", "-qm", "formal base")
            base = git("rev-parse", "HEAD")
            new = root / "plugins/mindie-agent-trae/new.py"
            new.parent.mkdir(parents=True)
            new.write_text("# carrier source\n")
            git("add", ".")
            git("commit", "-qm", "add carrier")
            revisions = carrier.verify_formal_source(root, base)
            self.assertEqual(revisions["formal_base_revision"], base)
            self.assertEqual(revisions["carrier_revision"], git("rev-parse", "HEAD"))
            self.assertNotEqual(revisions["carrier_revision"], base)
            formal.write_text("# altered formal source\n")
            with self.assertRaisesRegex(ValueError, "formal plugin differs"):
                carrier.verify_formal_source(root, base)

    def test_rejects_external_profile_before_writing(self):
        carrier = load("materialize")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / "workspace"
            workspace.mkdir()
            with self.assertRaisesRegex(ValueError, "profile.*workspace"):
                carrier.materialize(
                    workspace, Path(directory) / "profile.json", workspace / "python", workspace / "out"
                )
            self.assertFalse((workspace / "out").exists())

    def test_rejects_profile_python_mismatch(self):
        carrier = load("materialize")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            python = workspace / "python"
            python.touch()
            profile = workspace / "profile.json"
            profile.write_text(json.dumps({"python": "/elsewhere/python"}))
            with self.assertRaisesRegex(ValueError, "profile Python"):
                carrier.materialize(workspace, profile, python, workspace / "out")


class TraceTests(unittest.TestCase):
    def test_native_mcp_and_shell_records_remain_exact(self):
        trace = load("trace")
        events = [
            {"type": "thread.started", "thread_id": "real-session"},
            {"type": "turn.started"},
            {"type": "item.started", "item": {
                "id": "m1", "type": "mcp_tool_call", "server": "mindie-tools",
                "tool": "knowledge_query", "arguments": {"domain": "mindie-sd"},
            }},
            {"type": "item.completed", "item": {
                "id": "m1", "type": "mcp_tool_call", "server": "mindie-tools",
                "tool": "knowledge_query", "arguments": {"domain": "mindie-sd"},
                "result": {"structured_content": {"domain": "mindie-sd"}}, "status": "completed",
            }},
            {"type": "item.completed", "item": {
                "id": "s1", "type": "command_execution", "command": "echo knowledge_query", "exit_code": 0,
            }},
            {"type": "item.completed", "item": {"id": "a1", "type": "agent_message", "text": "answer"}},
            {"type": "turn.completed", "usage": {"input_tokens": 1}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "events.jsonl"
            raw.write_text("\n".join(json.dumps(event) for event in events) + "\n")
            result = trace.adapt(raw, Path(directory) / "adapted")
            output = Path(result["events_path"])
            self.assertEqual([json.loads(line) for line in output.read_text().splitlines()], events)
            self.assertEqual(result["host_kind"], "traecli")
            self.assertEqual(result["native_mcp_items"], 2)
            self.assertEqual(result["event_lines"], list(range(1, 8)))

    def test_does_not_complete_failed_or_partial_turn(self):
        trace = load("trace")
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "events.jsonl"
            raw.write_text(
                '{"type":"thread.started","thread_id":"s"}\n'
                '{"type":"turn.failed","error":{"message":"unavailable"}}\n'
            )
            result = trace.adapt(raw, Path(directory) / "adapted")
            self.assertEqual(result["turn_status"], "failed")
            self.assertNotIn("turn.completed", Path(result["events_path"]).read_text())

    def test_rejects_non_json_diagnostic_stream(self):
        trace = load("trace")
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "events.jsonl"
            raw.write_text("WARNING: this belongs in stderr\n")
            with self.assertRaisesRegex(ValueError, "line 1"):
                trace.adapt(raw, Path(directory) / "adapted")


if __name__ == "__main__":
    unittest.main()
