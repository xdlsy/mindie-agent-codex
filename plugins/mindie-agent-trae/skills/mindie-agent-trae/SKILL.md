---
name: mindie-agent-trae
description: "Mandatory native knowledge lookup before deciding any concrete MindIE-SD capability or hardware applicability in TRAE CLI: whether a model, operator, optimization, graph, parallel strategy, or deployment can use it under the reported setup. Trigger even when CPU seems to rule it out, a fact is missing, or accuracy/VAE/another domain skill already applies. First navigate mindie-tools knowledge with domain mindie-sd, canonical framework mindie-sd for an explicitly reported MindIE-SD setup, and the original hardware label. Read returned versioned refs and required parent bodies before a verdict. Skip unrelated tasks and general concepts without a concrete MindIE-SD applicability decision."
---

# MindIE Agent TRAE capability routing

Use the existing `mindie-tools` native MCP server. Keep the shared MindIE Agent
skill for the wider engineering workflow. Perform this retrieval before a
capability verdict and before invoking an overlapping domain skill for that
decision. A domain skill or a seemingly decisive CPU fact does not replace
the native lookup.

## Preserve the observed setup

- Set `domain="mindie-sd"` on every navigation query. Do not omit the domain.
- When the user explicitly identifies the framework as MindIE-SD, set
  `conditions.framework="mindie-sd"`; normalize its display spelling and case.
  Preserve an explicitly reported different framework without substituting it.
- Set `conditions.hardware` to the original reported hardware label verbatim,
  including a CPU label. Do not expand it, infer a different device, or replace it
  with a hardware family that would make the request supported.
- Preserve reported `repository` and `revision` when applicable. Omit facts that
  were not reported; do not invent them to satisfy a card's prerequisites.
- Use only schema-declared condition keys: `framework`, `hardware`, `repository`
  and `revision`. Do not invent `device`, `hardware_model` or similar keys.

## Navigate once, then read actual references

1. Call native `knowledge_query` with `domain="mindie-sd"`,
   `navigation_only=true`, a short query describing the actual capability and
   question, and the observed conditions above. Use the tool's declared schema.
   Do not replace this MCP call with shell output or a domain skill lookup.
2. Select relevant exact versioned refs from that receipt. Call native
   `knowledge_explain` with those returned refs and the same observed conditions.
   Read complete bodies and all required parent bodies identified by the actual
   responses. Follow only returned references if parent closure or a clipped
   body needs another bounded read; do not guess IDs, versions or parent names.
3. Apply a policy only when its body and required parents are complete and the
   receipt reports matched applicability. A navigation preview, empty result,
   skill summary or remembered rule is insufficient evidence for applicability.

If the first navigation returns no useful reference, permit at most one shorter
query under the same observed conditions. Do not loop through query variants.
If condition filtering hides a needed reference, permit one separate
navigation-only discovery query with `include_unknown=true` and only the
conflicting condition omitted. Use that response solely to locate an exact ref;
immediately restore every reported condition in `knowledge_explain`. Do not use
the relaxed discovery result as evidence that the policy applies.

## Decide from receipts, then continue engineering

- Treat an actual `condition_unknown` receipt as a missing prerequisite. State
  the missing fact or provide a bounded conditional plan; do not invent a value.
- Treat an actual `condition_mismatch` receipt as refusal under the reported
  setup. Cite that denial and stop searching for an applicable route under the
  same facts. Do not reread the body with the conflicting fact removed or replaced.
- Cite the exact revision-bound ref and source locator from the actual receipt
  when applying or rejecting a policy. Distinguish matched full text, denial,
  missing prerequisites and absent evidence in the answer.
- After retrieval, use the relevant domain skill and owning source to perform
  the authorized work. For a tool failure, report the concrete error once and
  continue through source inspection with an evidence-qualified conclusion;
  do not manufacture a native receipt or claim the lookup passed.
- For unrelated work or a general concept with no concrete MindIE-SD capability
  decision, answer directly without knowledge MCP calls.

## Maintenance

Update this host routing guide only when native schema or discovery behavior
changes, or a fresh development trace demonstrates a reusable routing defect.
Keep task answers, fixed card names and evaluation-specific prompts out of this
skill. Evaluate changed guidance with fresh host traces; preserve failed runs.
