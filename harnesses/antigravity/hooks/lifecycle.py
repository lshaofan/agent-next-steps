#!/usr/bin/env python3
"""
Antigravity lifecycle hook for agent-next-steps:
1. PreInvocation (invocationNum == 0): marks any previous turn's active chip
   batches in the same conversation as expired when the user starts a new turn.
2. PreToolUse (matching suggest_next_steps): records the calling conversationId
   and items hash so the MCP server binds the new batch to its conversation.
Always fails open and never modifies tool arguments or blocks turns.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

HOOKS_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = HOOKS_DIR.parent
BIN_DIR = PLUGIN_ROOT / "bin"
if str(BIN_DIR) not in sys.path:
    sys.path.insert(0, str(BIN_DIR))

from state_store import (  # noqa: E402
    compute_items_hash,
    normalize_items,
    on_user_turn_start,
    record_pending_binding,
    resolve_data_dir,
)


def _extract_suggest_items(tool_call: Dict[str, Any]) -> Optional[Any]:
    name = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}
    if not isinstance(args, dict):
        args = {}

    if "suggest_next_steps" in name:
        return args.get("items")

    tool_name = str(args.get("ToolName") or args.get("toolName") or args.get("name") or "")
    server_name = str(args.get("ServerName") or args.get("serverName") or "")
    if "suggest_next_steps" in tool_name or "next-steps" in server_name:
        nested = args.get("Arguments") or args.get("arguments") or {}
        if isinstance(nested, dict):
            return nested.get("items")
        return args.get("items")

    if "mcp" in name.lower() and isinstance(args.get("items"), list):
        return args.get("items")

    return None


def main() -> None:
    raw = sys.stdin.read().strip()
    if not raw:
        sys.stdout.write("{}\n")
        return

    try:
        payload = json.loads(raw)
    except Exception:
        sys.stdout.write("{}\n")
        return

    event = str(payload.get("hookEventName") or "")
    conv_id = str(payload.get("conversationId") or "")
    data_dir = resolve_data_dir()

    try:
        if event == "PreInvocation":
            inv_num = payload.get("invocationNum", 0)
            try:
                inv_num = int(inv_num)
            except Exception:
                inv_num = 0
            if inv_num == 0 and conv_id:
                on_user_turn_start(data_dir, conv_id)
            sys.stdout.write("{}\n")
            return

        if event == "PreToolUse":
            tool_call = payload.get("toolCall") or {}
            if isinstance(tool_call, dict) and conv_id:
                raw_items = _extract_suggest_items(tool_call)
                if raw_items is not None or "suggest_next_steps" in str(tool_call.get("name") or ""):
                    norm = normalize_items(raw_items)
                    record_pending_binding(data_dir, conv_id, compute_items_hash(norm))
            sys.stdout.write('{"decision":"allow"}\n')
            return
    except Exception:
        if event == "PreToolUse":
            sys.stdout.write('{"decision":"allow"}\n')
        else:
            sys.stdout.write("{}\n")
        return

    sys.stdout.write("{}\n")


if __name__ == "__main__":
    main()
