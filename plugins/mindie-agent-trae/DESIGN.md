# TRAE CLI carrier for MindIE Agent

This is a source builder for a workspace-bound native TRAE CLI plugin. The
materialized plugin uses the existing formal MindIE Agent runtime and copies
the existing skill and references byte for byte. The pinned source revision is
`79180f331bcb5d0767251479ef4ea0485f9c117c`; the original Codex plugin remains
the owner of the shared entry, tools, profile schema and knowledge workflow.
Carrier version `0.1.41` adds the separate `mindie-agent-trae` host routing
skill alongside the original `mindie-agent` skill. Shared runtime seed remains
`0.1.40`; `binding.json` records both versions independently.

## Boundaries and data flow

`materialize.py` accepts an explicit workspace, existing profile, runtime
Python and new output directory. It verifies that the formal plugin tree has
no tracked difference from the fixed fork and verifies the profile binding,
then writes `.codex-plugin/plugin.json`, `.mcp.json`, `skills/` and
`binding.json`. The new output must not already exist. Runtime Python retains
its venv path even when the executable is a symlink to the system Python.
Carrier-only commits are permitted; `binding.json` separately records
`formal_base_revision` and the actual `carrier_revision`.
Formal plugin untracked files and ignored extra skill files are rejected before
copying, so materialized skills cannot include unpinned local additions.
Copy the additional TRAE skill from this carrier's source directory after
copying the formal skill tree. Keep its name distinct from the shared skill.

The two native MCP servers use the explicit runtime Python to launch the
formal `scripts/hook_launcher.py --seed 0.1.40 tools-mcp` or `remote-mcp`.
The explicit environment binds `MINDIE_AGENT_CONFIG`, `MINDIE_CONFIG_HOME`,
`MINDIE_DATA_HOME`, `MINDIE_REMOTE_STATE_DIR`, `PLUGIN_ROOT` and `PLUGIN_DATA`.
It creates a private runtime directory for `XDG_RUNTIME_DIR` and sets
`DBUS_SESSION_BUS_ADDRESS` to an empty string for bounded MCP startup.
The remote server retains the shared `codex` tool profile. The existing
profile's internal host can remain `codex`; external carrier and trace
provenance identify the real host as `traecli`.

This carrier contributes skills and MCP servers. It does not register lifecycle
hooks, so automatic session preparation and Stop capture are outside this
delivery. The byte-frozen original `hooks/hooks.json` is read only to record
its checksum. No knowledge implementation, existing test, original MCP
manifest, runtime package or old project is modified. No NPU work is launched.

## Materialize and install

Run from the pinned fork. Paths in this example belong to the current task:

```bash
python3 plugins/mindie-agent-trae/scripts/materialize.py \
  --workspace /data00/huawei/lsy/agent-native \
  --profile /data00/huawei/lsy/agent-native/.tmp/20261202-110000_stage23/trae-profile-v2.json \
  --python /data00/huawei/lsy/agent-native/.tmp/20261202-110000_stage23/p106-runtime/bin/python \
  --output /data00/huawei/lsy/agent-native/.tmp/20261202-110000_stage23/trae-host-dev/trae-plugin-v4
traecli plugin validate --path \
  /data00/huawei/lsy/agent-native/.tmp/20261202-110000_stage23/trae-host-dev/trae-plugin-v4
python3 plugins/mindie-agent-trae/scripts/install.py \
  --workspace /data00/huawei/lsy/agent-native \
  --plugin /data00/huawei/lsy/agent-native/.tmp/20261202-110000_stage23/trae-host-dev/trae-plugin-v4
```

`install.py` runs native validation, installation and listing with
`TRAE_HOME=<workspace>/.trae` and `TRAECLI_HOME=<workspace>/.trae/cli`. It uses
marketplace `workspace-mindie` and plugin name `mindie-agent-trae`, without
user-level registration. The caller needs write access to the project `.trae`.
The task's main agent owns actual registration and final discovery verification.
Authentication is managed by TRAE CLI; this script neither copies nor creates
credentials.
Both home paths are resolved and checked against the workspace before any
installer subprocess runs; a CLI-home symlink to an external directory is rejected.

For a temporary MCP-only host session before registration, pass the exact
`cli_overrides` argument array from `binding.json` to `traecli exec --json`.
That override is native TOML for the entire `mcp_servers` table. It does not
load the plugin skill. Skill discovery must be separately verified after
installation. Do not combine temporary overrides and installed servers from
multiple configuration sources in the same acceptance session.

## Native host trace

Capture stdout and stderr separately, then adapt the raw stdout file:

```bash
traecli exec --json --sandbox read-only -C /path/to/acceptance-workspace \
  -o answer.md "The registered user prompt" > raw-events.jsonl 2> exec.stderr.log
python3 plugins/mindie-agent-trae/scripts/trace.py \
  --raw raw-events.jsonl --output /path/to/new/trace-evidence
```

`trace.py` writes `events.jsonl` preserving every parsed native event dictionary
without converting event types or result fields. Native `thread.started`,
`turn.*`, `item.*`, `mcp_tool_call`, tool arguments and receipts remain directly
consumable by the shared `routing_audit.read_trace`. Native shell events remain
shell events; a command mentioning a tool is not an MCP receipt. Unknown
events are preserved. Malformed JSON, non-event objects and empty streams fail
before an output directory is created. Failed or incomplete streams never gain
synthetic completion events.
Unknown events with a null or non-object `item` remain intact and do not
participate in the native MCP item count.

`trace-provenance.json` holds `host_kind=traecli`, source format and path,
raw/output SHA256 values, source line numbers, observed thread IDs, native MCP
item event count and final observed turn status. The MCP count includes both
start and completion item events; it is not a successful-call count. Routing
pass remains unset until the independent routing audit evaluates the real
first turn. Unit test fixtures are synthetic and are not host acceptance evidence.

## Validation and handoff

The independent stdlib suite runs with:

```bash
python3 -m unittest discover -s plugins/mindie-agent-trae/tests -v
```

It covers formal entry and exact skill reuse, workspace isolation, profile
Python mismatch, carrier-only commits with unchanged formal source, exact
MCP/shell event preservation, failed turns and malformed stdout. The recorded
test-first run failed because the two implementation modules were not yet
present. The added revision test failed before its implementation. After
implementation, all seven tests passed.
Independent review added four separate regressions for null-item event
preservation, untracked and ignored extra skills, and a CLI-home symlink outside
the workspace. Each failed before its fix; all eleven tests pass after the
review fixes. The original seven-test file remains unchanged in this round.
The host routing skill adds two new carrier tests, bringing the suite to
thirteen. Native validation recognizes both skills. The guide's structural
validator passes; structural and bundling tests do not establish model routing
success. Preserve failed host traces as development regressions and use new
independent prompts to assess a revised guide. Keep the same host guide across
comparison arms and change only the registered target-card visibility.
Native TRAE CLI 0.218.0 validation recognized one skill and MCP server config.
The temporary native TOML override was parsed and compared with the generated
MCP configuration. The original hook checksum remains
`ea80d0815485ba5f762ff5275f1e40817130694870405237dbd65d03f28f9981`.

Evidence belongs to `.tmp/20261202-110000_stage23/trae-host-dev/`. Real host
first-turn routing, project discovery, MindIE-SD capability acceptance and
InferMatrixCopilot review are final integration gates owned by the main agent.
This subtask supplies no performance or NPU accuracy claim. Rollback removes
only the new local carrier registration and this task's generated plugin.

The implementation stayed inside the assigned new directory. Independent
work ran alongside the main agent's MCP/knowledge changes, with no shared
source edits. No public README, acceptance targets, existing tests or skill
policy was changed. The host configuration finding is recorded here for the
main agent to decide whether it should become a reusable case.

## Directory aliases and venv identity

Resolve interpreter parent directories and retain the selected interpreter
leaf, so directory aliases such as macOS `/var` and `/private/var` identify
the same venv without following its Python symlink to the system executable.
Compare profile Python using the same identity. Different venv parents remain
different even when their interpreter leaves share a system target.

Resolve formal scripts and plugin-binding directory paths before comparison.
Keep physically resolved workspace boundaries: an external interpreter parent
or external CLI-home directory symlink is rejected before output creation or
installer subprocesses. A venv Python leaf pointing to system Python is allowed.
After physical validation, retain the caller's venv, profile, data and home
path spellings in emitted configuration. Directory alias normalization governs
identity and containment, while these public output paths keep their spelling.

Ten new tests simulate aliases on Linux and cover accepted bindings plus
external-parent, cross-venv and CLI-home negative controls. Together with the
unchanged original thirteen tests, twenty-three tests pass. Two new cases run
the original materialization and external-CLI-home tests under an aliased
temporary directory without editing those frozen tests. A plugin materialized
through these aliases also passes native TRAE CLI validation. This evidence
does not claim macOS execution; rerun the suite on macOS's default temporary
directory before declaring platform acceptance.
