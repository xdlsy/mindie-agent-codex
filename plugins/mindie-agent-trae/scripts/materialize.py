"""Build a workspace-bound TRAE plugin using the pinned formal MindIE entry.
[Role] Materialize native plugin resources and explicit stdio configuration.
[Invariants] No new tools, no profile mutation, no copied or modified hooks.
[Timeouts & Locks] Each Git lookup has a five-second deadline; no locks.
[Side-Effect Policy] Creates the new plugin and its isolated XDG runtime directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


SOURCE_ROOT = Path(__file__).resolve().parents[3]
PINNED_REVISION = "79180f331bcb5d0767251479ef4ea0485f9c117c"
SHARED_SEED_VERSION = "0.1.40"


def workspace_path(workspace: Path, path: Path, label: str) -> Path:
    path = path.expanduser().resolve()
    if not path.is_relative_to(workspace):
        raise ValueError(f"{label} must be inside the workspace")
    return path


def interpreter_identity(path: Path) -> Path:
    """Resolve directory aliases while retaining the venv interpreter leaf."""
    selected = path.expanduser()
    return selected.parent.resolve() / selected.name


def toml_value(value):
    """Encode the small stdio config shape accepted by native CLI -c."""
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(key)} = {toml_value(item)}" for key, item in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(item) for item in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def verify_formal_source(root: Path, base: str = PINNED_REVISION) -> dict:
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=5
    ).strip()
    diff = subprocess.run(
        ["git", "-C", str(root), "diff", "--quiet", base, "--", "plugins/mindie-agent"], timeout=5
    )
    if diff.returncode == 1:
        raise ValueError("formal plugin differs from the pinned revision")
    diff.check_returncode()
    status = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--", "plugins/mindie-agent"],
        text=True, timeout=5,
    )
    if any(line.startswith("?? ") for line in status.splitlines()):
        raise ValueError("formal plugin contains untracked files outside the pinned tree")
    skill_status = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--ignored", "--",
         "plugins/mindie-agent/skills"], text=True, timeout=5,
    )
    if any(line.startswith("!! ") for line in skill_status.splitlines()):
        raise ValueError("formal skill contains ignored files outside the pinned tree")
    return {"formal_base_revision": base, "carrier_revision": revision}


def materialize(workspace: Path, profile: Path, python: Path, output: Path, data_home: Path | None = None) -> dict:
    workspace = workspace.expanduser().resolve(strict=True)
    profile_spelling = profile.expanduser().absolute()
    python_spelling = python.expanduser().absolute()
    data_spelling = (data_home or profile_spelling.parent / "trae-data").expanduser().absolute()
    profile = workspace_path(workspace, profile, "profile")
    output = workspace_path(workspace, output, "output")
    data_home = workspace_path(workspace, data_spelling, "data home")
    # A venv Python is normally a symlink to a system binary; preserve its venv path.
    python = interpreter_identity(python)
    if not python.is_relative_to(workspace) or not python.is_file():
        raise ValueError("runtime Python must be a file inside the workspace")
    config = json.loads(profile.read_text(encoding="utf-8"))
    configured_python = config.get("python")
    if not isinstance(configured_python, str) or interpreter_identity(Path(configured_python)) != python:
        raise ValueError("profile Python must equal the selected runtime Python")
    formal = SOURCE_ROOT / "plugins/mindie-agent"
    launcher = formal / "scripts/hook_launcher.py"
    runtime_scripts = config.get("runtime_scripts", str(launcher.parent))
    if not isinstance(runtime_scripts, str) or Path(runtime_scripts).expanduser().resolve() != launcher.parent:
        raise ValueError("profile runtime_scripts must refer to the pinned formal scripts")
    revisions = verify_formal_source(SOURCE_ROOT)
    if output.exists():
        raise FileExistsError(f"plugin output already exists: {output}")
    env = {
        "MINDIE_AGENT_CONFIG": str(profile_spelling),
        "MINDIE_CONFIG_HOME": str(profile_spelling.parent),
        "MINDIE_DATA_HOME": str(data_spelling),
        "MINDIE_REMOTE_STATE_DIR": str(data_spelling / "remote-state"),
        "PLUGIN_ROOT": str(formal),
        "PLUGIN_DATA": str(data_spelling / "plugin-data"),
        "XDG_RUNTIME_DIR": str(data_spelling / "runtime"),
        "DBUS_SESSION_BUS_ADDRESS": "",
    }
    servers = {}
    for name, role, timeout in (("mindie-tools", "tools-mcp", 510), ("mindie-remote-dev", "remote-mcp", 720)):
        servers[name] = {
            "command": str(python_spelling),
            "args": ["-B", str(launcher), "--seed", SHARED_SEED_VERSION, role],
            "env": dict(env),
            "startup_timeout_sec": 120,
            "tool_timeout_sec": timeout,
        }
    servers["mindie-remote-dev"]["env"]["REMOTE_DEV_HARNESS_PROFILE"] = "codex"
    output.mkdir(parents=True)
    (data_home / "runtime").mkdir(parents=True, mode=0o700, exist_ok=True)
    shutil.copytree(formal / "skills", output / "skills")
    shutil.copytree(
        Path(__file__).resolve().parents[1] / "skills/mindie-agent-trae", output / "skills/mindie-agent-trae"
    )
    (output / ".codex-plugin").mkdir()
    shutil.copyfile(
        Path(__file__).resolve().parents[1] / ".codex-plugin/plugin.json", output / ".codex-plugin/plugin.json"
    )
    (output / ".mcp.json").write_text(json.dumps({"mcpServers": servers}, indent=2) + "\n", encoding="utf-8")
    binding = {
        "schema": "mindie-trae-carrier/1",
        "host_kind": "traecli",
        "shared_adapter_host": config.get("host", "codex"),
        "carrier_version": json.loads((output / ".codex-plugin/plugin.json").read_text())["version"],
        "shared_seed_version": SHARED_SEED_VERSION,
        **revisions,
        "plugin_path": str(output),
        "profile_path": str(profile_spelling),
        "python": str(python_spelling),
        "data_home": str(data_spelling),
        "launcher_sha256": hashlib.sha256(launcher.read_bytes()).hexdigest(),
        "frozen_hooks_sha256": hashlib.sha256((formal / "hooks/hooks.json").read_bytes()).hexdigest(),
        "hooks_loaded": False,
        "cli_overrides": ["-c", "mcp_servers=" + toml_value(servers)],
    }
    (output / "binding.json").write_text(json.dumps(binding, indent=2) + "\n", encoding="utf-8")
    return binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("workspace", "profile", "python", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    parser.add_argument("--data-home", type=Path)
    args = parser.parse_args()
    print(json.dumps(materialize(args.workspace, args.profile, args.python, args.output, args.data_home), indent=2))


if __name__ == "__main__":
    main()
