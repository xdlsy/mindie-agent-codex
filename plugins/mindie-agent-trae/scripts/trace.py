"""Preserve TRAE exec stdout events with separate source provenance.
[Role] Provide native events consumable by the shared routing audit.
[Invariants] Event dictionaries stay exact; shell calls never become MCP calls.
[Timeouts & Locks] Local file reads and writes only; no locks.
[Side-Effect Policy] Creates a new evidence directory, never edits the raw stream.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def adapt(raw: Path, output: Path) -> dict:
    raw = raw.resolve(strict=True)
    payload = raw.read_bytes()
    events, lines = [], []
    for number, line in enumerate(payload.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError as error:
            raise ValueError(f"invalid native JSONL at line {number}: {error}") from error
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            raise ValueError(f"native event needs an object and string type at line {number}")
        events.append(event)
        lines.append(number)
    if not events:
        raise ValueError("native event stream is empty")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    events_path = output / "events.jsonl"
    events_path.write_text(
        "".join(json.dumps(event, ensure_ascii=False) + "\n" for event in events), encoding="utf-8"
    )
    last = events[-1]["type"]
    report = {
        "schema": "mindie-trae-trace/1",
        "host_kind": "traecli",
        "source_format": "traecli-exec-stdout-jsonl",
        "raw_path": str(raw),
        "raw_sha256": hashlib.sha256(payload).hexdigest(),
        "events_path": str(events_path),
        "events_sha256": hashlib.sha256(events_path.read_bytes()).hexdigest(),
        "event_lines": lines,
        "thread_ids": [
            event["thread_id"] for event in events if event["type"] == "thread.started" and "thread_id" in event
        ],
        "native_mcp_items": sum(
            event["item"].get("type") == "mcp_tool_call" for event in events if isinstance(event.get("item"), dict)
        ),
        "turn_status": "completed" if last == "turn.completed" else "failed" if last == "turn.failed" else "unknown",
        "routing_pass": None,
    }
    (output / "trace-provenance.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(adapt(args.raw, args.output), indent=2))


if __name__ == "__main__":
    main()
