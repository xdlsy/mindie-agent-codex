"""Install a materialized carrier in the workspace's TRAE home.
[Role] Delegate registration to the native TRAE CLI installer.
[Invariants] No user-home registration and no credential or hook mutation.
[Timeouts & Locks] Native installation has a two-minute deadline.
[Side-Effect Policy] Native CLI may write only the selected project TRAE home.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess

from materialize import workspace_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--plugin", type=Path, required=True)
    parser.add_argument("--traecli", default="traecli")
    args = parser.parse_args()
    workspace_spelling = args.workspace.expanduser().absolute()
    workspace = workspace_spelling.resolve(strict=True)
    plugin = workspace_path(workspace, args.plugin, "plugin")
    binding = json.loads((plugin / "binding.json").read_text(encoding="utf-8"))
    bound_path = binding.get("plugin_path")
    if (
        binding.get("host_kind") != "traecli"
        or not isinstance(bound_path, str)
        or Path(bound_path).expanduser().resolve() != plugin
    ):
        raise ValueError("expected the workspace-bound TRAE carrier")
    trae_home = workspace_spelling / ".trae"
    cli_home = trae_home / "cli"
    workspace_path(workspace, trae_home, "TRAE home")
    workspace_path(workspace, cli_home, "TRAE CLI home")
    env = dict(os.environ, TRAE_HOME=str(trae_home), TRAECLI_HOME=str(cli_home))
    subprocess.run(
        [args.traecli, "plugin", "validate", "--path", str(plugin)], env=env, check=True, timeout=120
    )
    subprocess.run(
        [args.traecli, "plugin", "install", "--yes", "--name", "mindie-agent-trae",
         "--marketplace-name", "workspace-mindie", str(plugin)], env=env, check=True, timeout=120
    )
    subprocess.run([args.traecli, "plugin", "list"], env=env, check=True, timeout=120)


if __name__ == "__main__":
    main()
