"""Carrier-level contracts for the additional TRAE routing skill."""

import json
from pathlib import Path
import tempfile
import unittest

from test_trae_host import ROOT, load


class HostRoutingSkillTests(unittest.TestCase):
    def test_materialization_adds_trae_guide_without_changing_shared_skill_or_seed(self):
        carrier = load("materialize")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            python = workspace / "runtime/bin/python"
            python.parent.mkdir(parents=True)
            python.touch()
            profile = workspace / "profile.json"
            profile.write_text(json.dumps({"python": str(python)}))
            output = workspace / "plugin"
            binding = carrier.materialize(workspace, profile, python, output)
            manifest = json.loads((output / ".codex-plugin/plugin.json").read_text())
            self.assertEqual(manifest["version"], "0.1.41")
            self.assertEqual(
                {path.parent.name for path in (output / "skills").glob("*/SKILL.md")},
                {"mindie-agent", "mindie-agent-trae"},
            )
            shared = carrier.SOURCE_ROOT / "plugins/mindie-agent/skills/mindie-agent/SKILL.md"
            guide = ROOT / "skills/mindie-agent-trae/SKILL.md"
            self.assertEqual((output / "skills/mindie-agent/SKILL.md").read_bytes(), shared.read_bytes())
            self.assertEqual((output / "skills/mindie-agent-trae/SKILL.md").read_bytes(), guide.read_bytes())
            self.assertEqual(binding["formal_base_revision"], carrier.PINNED_REVISION)
            servers = json.loads((output / ".mcp.json").read_text())["mcpServers"]
            for server in servers.values():
                seed_index = server["args"].index("--seed")
                self.assertEqual(server["args"][seed_index + 1], "0.1.40")

    def test_routing_guide_evaluations_cover_decision_and_skip_workflows(self):
        directory = ROOT / "skills/mindie-agent-trae"
        evaluations = json.loads((directory / "evals/evals.json").read_text())
        self.assertEqual(evaluations["skill_name"], "mindie-agent-trae")
        cases = evaluations["evals"]
        self.assertGreaterEqual(len(cases), 2)
        self.assertEqual({case["route"] for case in cases}, {"consult", "skip"})
        for case in cases:
            self.assertTrue(case["prompt"].strip())
            self.assertTrue(case["expected_output"].strip())
            self.assertTrue(case["expectations"])


if __name__ == "__main__":
    unittest.main()
