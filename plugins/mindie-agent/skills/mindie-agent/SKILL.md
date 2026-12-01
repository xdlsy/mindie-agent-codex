---
name: mindie-agent
description: "Ascend NPU, vLLM-Ascend, xLLM, MindIE-SD, AscendC, and Triton engineering workflow using out-of-the-box mindie-remote-dev (10-tool codex profile) and mindie-tools MCP servers, including cross-component MindIE-SD capability, quantization and source checks, L1-L4 graded knowledge, and the read-only mindie_doctor health check."
---

# MindIE Agent (Ascend NPU Engineering Workflow)

## 1. Non-Blocking Task Continuity Rule
- **MindIE tools are accelerators, never roadblocks.** `remote-dev`, `coordinator`, `knowledge`, and `mindie_doctor` are optional helpers; the task must continue even when one is unavailable.
- If any tool fails, report the concrete error once and continue immediately through native `ssh`/`scp` or task-local scripts. Before repeating an uncertain remote write, reconcile its actual state first; never silently retry.
- `mindie_doctor` is a read-only readiness check (runtime, config, consent, SSH/NPU probe). Treat its failure as a diagnostic fact, not as permission to stop the user's task.

## 2. Silent Default-On Tooling
- `mindie-remote-dev` exposes the curated 10-tool Codex profile: `remote_exec_command`, `remote_write_stdin`, `remote_view_image`, `remote_apply_patch`, `remote_auth`, `remote_probe`, `remote_artifact_pull`, `remote_artifact_push`, `remote_job_status`, and `remote_job_stop`.
- `mindie-tools` exposes `mindie_doctor`, `mindie_status`, `diagnostics_status`, `diagnostics_bundle`, `profiler`, `sim`, `coordinator`, `debugger`, `rsi_loop`, `experiment_ledger`, and the five `knowledge_*` tools.
- Privacy modes are explicit: `contribute` (community PRs), `local-only` (local capture only, zero GitHub upload, no `gh` required), and `read-only` (no capture).
- Physical NPU exclusivity: acquire a `coordinator` lease (or verify an existing reservation) before benchmarks, profiling, or workloads; check existing `execution_id` / `job_id` handles before resubmitting.

## 3. Code-First Investigation & L1-L4 Knowledge Loop
- For a concrete defect, inspect the owning code and its callers. For a question about whether a real model, framework, or device can use a MindIE-SD capability, do a bounded native lookup before giving the disposition, even if a reported condition suggests rejection. General concepts and unrelated work can proceed directly. A missed lookup or unavailable tool does not block an evidence-qualified answer.
- Two-step retrieval:
  1. Call `knowledge_query` with `domain="mindie-sd"`, `navigation_only=true`, and a concise query including exact feature names and the problem. Supply observed conditions under the declared keys `framework`, `hardware`, `repository`, or `revision` as applicable; use canonical `framework="mindie-sd"` for a MindIE-SD deployment and preserve the reported hardware value exactly. Keep an original hardware label verbatim instead of expanding it into a narrative description. Do not invent keys such as `hardware_model`. Use returned `cards` refs, not guessed IDs or revisions. If necessary, try one shorter query using exact feature symbols.
  2. Call `knowledge_explain` with exact refs returned by navigation and the same observed conditions. If actual incompatibility filters out the relevant card, make a separate navigation-only discovery query with `include_unknown=true` and omit just the conflicting key to locate its exact ref. This ref is for checking the limit; immediately restore all reported conditions in `knowledge_explain`. Treat `condition_mismatch` as refusal, `condition_unknown` as a missing prerequisite, and only matched full text with the needed parent bodies as a basis for applying. Cite the full revision-bound URI and source locator when using or rejecting the policy. After a documented mismatch, cite that denial and stop looking for a usable route under the same facts. Do not repeat the full-text read without the conflicting fact or with a hypothetical substitute. Never present a preview as proof of applicability.
- Record `knowledge_feedback` when helpful; call `knowledge_distill` at `verified_milestone` or `completed`. L4 requires leave-one-out attribution.
- Use `rsi_loop` / `experiment_ledger` for multi-round kernel or serving optimization; prefer explicit `--time-window`, `--step-window`, or `--full-range` and `--clock-domain` for profiling.

## 4. Progressive References (Load Only When Needed)
- Tool schemas, profiler flags, and experiment ledger: [Domain Tooling](references/domain-skills.md)
- Diagnostic isolation and scale-up verification (`W1-W7`): [Diagnostic Reasoning](references/diagnostic-reasoning.md)
- Session, sharing, `mindie_doctor`, and SSH/NPU setup: [Capture & Operation Lifecycle](references/activation-lifecycle.md)
