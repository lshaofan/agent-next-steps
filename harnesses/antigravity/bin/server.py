#!/usr/bin/env python3
"""
Minimal local MCP App server for Antigravity: renders clickable follow-up prompt
chips at the bottom of replies with per-conversation auto-expiration and zero
external Python dependencies.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

BIN_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = BIN_DIR.parent
if str(BIN_DIR) not in sys.path:
    sys.path.insert(0, str(BIN_DIR))

from state_store import (  # noqa: E402
    create_batch,
    get_batch_state,
    mark_batch_used,
    normalize_items,
    resolve_data_dir,
)

DEFAULT_APP_HTML = PLUGIN_ROOT / "ui" / "app.html"
APP_URI = "ui://next-steps/chips.html"
APP_MIME = "text/html;profile=mcp-app"

RESOURCE_META = {
    "ui": {
        "prefersBorder": False,
    },
    "com.google.antigravity/ui": {
        "scrollable": False,
    },
}

SUGGEST_TOOL_DEF = {
    "name": "suggest_next_steps",
    "title": "Next Steps",
    "description": (
        "Render 1-2 clickable follow-up prompt chips at the bottom of a reply when wrapping up "
        "multi-step work, presenting options, or awaiting confirmation to proceed. "
        "Call order: write the complete final text reply first, then call this tool last; "
        "after it returns, end the turn without adding extra text."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "minItems": 1,
                "maxItems": 3,
                "description": (
                    "1-2 concise follow-up prompts in the conversation's language "
                    "(~6-18 words in English or ~12-40 chars in Chinese)."
                ),
                "items": {
                    "type": "object",
                    "properties": {
                        "prompt": {
                            "type": "string",
                            "description": "Exact prompt text sent as the next user message when clicked.",
                        },
                        "tag": {
                            "type": "string",
                            "description": (
                                "Optional short action label (1 word or 2-4 Chinese chars, "
                                "e.g. Commit, Verify, Continue). Never write a full sentence."
                            ),
                        },
                    },
                    "required": ["prompt"],
                },
            }
        },
        "required": ["items"],
    },
    "_meta": {
        "ui": {
            "resourceUri": APP_URI,
        },
        "ui/resourceUri": APP_URI,
    },
}

APP_GET_STATE_TOOL_DEF = {
    "name": "app_get_batch_state",
    "title": "Get Batch State",
    "description": "App-only tool to check whether a chip batch is still active for the current turn.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "batchId": {"type": "string"},
        },
        "required": ["batchId"],
    },
    "_meta": {
        "ui": {
            "visibility": ["app"],
        }
    },
}

APP_MARK_USED_TOOL_DEF = {
    "name": "app_mark_batch_used",
    "title": "Mark Batch Used",
    "description": "App-only tool to persist that a chip batch was clicked and should stay dismissed.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "batchId": {"type": "string"},
            "selectedIndex": {"type": "integer"},
        },
        "required": ["batchId"],
    },
    "_meta": {
        "ui": {
            "visibility": ["app"],
        }
    },
}

DATA_DIR = resolve_data_dir()


def load_app_html() -> str:
    html_path = Path(os.environ.get("NEXT_STEPS_APP_HTML", str(DEFAULT_APP_HTML)))
    if not html_path.is_file():
        return "<!doctype html><html><body>UI bundle missing.</body></html>"
    return html_path.read_text(encoding="utf-8")


def send_response(msg: Dict[str, Any]) -> None:
    line = json.dumps(msg, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if req_id is None:
        return None

    if method == "initialize":
        proto = params.get("protocolVersion") or "2025-03-26"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {
                    "tools": {},
                    "resources": {},
                    "extensions": {
                        "io.modelcontextprotocol/ui": {
                            "mimeTypes": [APP_MIME],
                        }
                    },
                },
                "serverInfo": {
                    "name": "next-steps",
                    "version": "1.1.0",
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    SUGGEST_TOOL_DEF,
                    APP_GET_STATE_TOOL_DEF,
                    APP_MARK_USED_TOOL_DEF,
                ]
            },
        }

    if method == "tools/call":
        tool_name = params.get("name")
        args = params.get("arguments") or {}

        if tool_name == "suggest_next_steps":
            items = normalize_items(args.get("items"))
            if not items:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "isError": True,
                        "content": [{"type": "text", "text": "items must not be empty"}],
                    },
                }
            batch_id, _ = create_batch(DATA_DIR, items)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                f"Rendered {len(items)} interactive next-step chip(s) at the bottom of the reply. "
                                "Do not append any text below the chips; end the turn immediately "
                                "(if non-empty output is required, emit only a single zero-width space \\u200b)."
                            ),
                        }
                    ],
                    "structuredContent": {
                        "batchId": batch_id,
                        "items": items,
                    },
                },
            }

        if tool_name == "app_get_batch_state":
            batch_id = str(args.get("batchId") or "").strip()
            st = get_batch_state(DATA_DIR, batch_id)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(st, ensure_ascii=False)}],
                    "structuredContent": st,
                },
            }

        if tool_name == "app_mark_batch_used":
            batch_id = str(args.get("batchId") or "").strip()
            selected_index = args.get("selectedIndex")
            if not isinstance(selected_index, int):
                selected_index = None
            st = mark_batch_used(DATA_DIR, batch_id, selected_index=selected_index)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(st, ensure_ascii=False)}],
                    "structuredContent": st,
                },
            }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
        }

    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": APP_URI,
                        "name": "Next Steps Chips",
                        "description": "Inline clickable follow-up prompt chips",
                        "mimeType": APP_MIME,
                        "_meta": RESOURCE_META,
                    }
                ]
            },
        }

    if method == "resources/read":
        uri = params.get("uri")
        if uri != APP_URI:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32002, "message": f"Resource not found: {uri}"},
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "contents": [
                    {
                        "uri": APP_URI,
                        "mimeType": APP_MIME,
                        "text": load_app_html(),
                        "_meta": RESOURCE_META,
                    }
                ]
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> None:
    global DATA_DIR
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--data-dir", default=None)
    known, _ = parser.parse_known_args()
    DATA_DIR = resolve_data_dir(known.data_dir)

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            send_response(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
            )
            continue
        try:
            resp = handle_request(req)
        except Exception as exc:  # noqa: BLE001
            req_id = req.get("id")
            if req_id is None:
                continue
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": f"Internal error: {exc}"},
            }
        if resp is not None:
            send_response(resp)


if __name__ == "__main__":
    main()
