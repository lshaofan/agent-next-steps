"""Local stdio MCP server for Codex. No model calls or network access."""

import json
import sqlite3
import sys
from pathlib import Path

from reply_order import END_AFTER_CARDS, REPLY_ORDER
from state import batch_status, new_batch

URI = "ui://next-steps/codex.html"
MIME = "text/html;profile=mcp-app"
HTML = Path(__file__).resolve().parent / "ui" / "app.html"
RESOURCE = {"uri": URI, "name": "Next Steps", "mimeType": MIME,
            "_meta": {"ui": {"prefersBorder": False}}}
SUGGEST = "suggest_next_steps"
GET = "app_get_batch_state"
USED = "app_mark_batch_used"


def schema(properties, required):
    return {"type": "object", "properties": properties, "required": required,
            "additionalProperties": False}


ITEM = schema({"prompt": {"type": "string", "minLength": 1},
               "tag": {"type": "string", "maxLength": 12}}, ["prompt"])
TOOLS = [{
    "name": SUGGEST,
    "title": "Next Steps",
    "description": (
        "Offer one or two optional next user prompts after completing substantial work. "
        f"Use the conversation language and a short optional tag. {REPLY_ORDER}"
    ),
    "inputSchema": schema({"items": {"type": "array", "items": ITEM,
                                      "minItems": 1, "maxItems": 2}}, ["items"]),
    "_meta": {"ui": {"resourceUri": URI, "preferredModelDisplayMode": "inline"}, "ui/resourceUri": URI},
}]
for name, description in [(GET, "Check card status"), (USED, "Dismiss a selected group of cards")]:
    fields = {"batchId": {"type": "string"}}
    if name == USED:
        fields["selectedIndex"] = {"type": "integer", "minimum": 0, "maximum": 1}
    TOOLS.append({"name": name, "description": description,
                  "inputSchema": schema(fields, ["batchId"]),
                  "_meta": {"ui": {"visibility": ["app"]}}})


def result(message, **data):
    return {"content": [{"type": "text", "text": message}], **data}


def normalize(items):
    if not isinstance(items, list) or not 1 <= len(items) <= 2:
        return []
    choices = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("prompt"), str):
            return []
        prompt = item["prompt"].strip()
        if not prompt or "\n" in prompt or "\r" in prompt:
            return []
        if choices and choices[0]["prompt"] == prompt:
            continue
        choice = {"prompt": prompt}
        tag = item.get("tag")
        if isinstance(tag, str) and 0 < len(tag.strip()) <= 12:
            choice["tag"] = tag.strip()
        choices.append(choice)
    return choices


def call(params, supports_ui):
    name = params.get("name")
    args = params.get("arguments", {})
    meta = params.get("_meta", {})
    if not isinstance(meta, dict):
        meta = {}
    thread = meta.get("threadId")
    context = meta.get("x-codex-turn-metadata")
    turn = context.get("turn_id") if isinstance(context, dict) else meta.get("turnId")
    if not isinstance(turn, str) or not turn.strip():
        turn = None
    if not isinstance(thread, str) or not thread.strip():
        thread = None
    if not isinstance(args, dict):
        return result("Expected an arguments object.", isError=True)
    if name == SUGGEST:
        items = normalize(args.get("items"))
        if not items:
            return result("Provide one or two non-empty, single-line prompts.", isError=True)
        try:
            batch = new_batch(thread, turn) if thread and HTML.is_file() else None
        except (OSError, sqlite3.Error):
            batch = None
        # Some Codex builds read UI resources without announcing the extension.
        cards = bool(batch and supports_ui)
        mode = "cards" if cards else "text"
        data = {"mode": mode, "items": items}
        if batch:
            data.update(batchId=batch, verifyBeforeSend=True)
        if cards:
            return result(f"Cards requested. {END_AFTER_CARDS}", structuredContent=data)
        numbered = "\n".join(f"{i}. {item['prompt']}" for i, item in enumerate(items, 1))
        return result(f"Text mode. Append only these suggestions:\n{numbered}", structuredContent=data)
    if name in (GET, USED):
        batch = args.get("batchId")
        if not isinstance(batch, str) or not batch:
            return result("Missing batchId.", isError=True)
        if not thread:
            return result("Missing Codex thread context.", isError=True)
        try:
            status = batch_status(thread, batch, mark_used=name == USED)
        except (OSError, sqlite3.Error):
            return result("Card status unavailable.", isError=True)
        data = {"batchId": batch, "status": status}
        return result(json.dumps(data), structuredContent=data)
    return result("Unknown tool", isError=True)


def handle(req, supports_ui):
    method = req.get("method")
    params = req.get("params", {})
    if not isinstance(params, dict):
        return {"error": {"code": -32602, "message": "Expected object parameters"}}
    if method == "initialize":
        data = {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "serverInfo": {"name": "next-steps", "version": "0.1.0"},
                "capabilities": {"tools": {}, "resources": {}}}
    elif method == "ping":
        data = {}
    elif method == "tools/list":
        data = {"tools": TOOLS}
    elif method == "tools/call":
        data = call(params, supports_ui)
    elif method == "resources/list":
        data = {"resources": [RESOURCE]}
    elif method == "resources/templates/list":
        data = {"resourceTemplates": []}
    elif method == "resources/read":
        if params.get("uri") != URI or not HTML.is_file():
            return {"error": {"code": -32002, "message": "Resource not found"}}
        data = {"contents": [{**RESOURCE, "text": HTML.read_text(encoding="utf-8")}]}
    else:
        return {"error": {"code": -32601, "message": "Unknown method"}}
    return {"result": data}


def main():
    supports_ui = False
    for line in sys.stdin:
        response = {"jsonrpc": "2.0", "id": None}
        try:
            req = json.loads(line)
            if not isinstance(req, dict) or not isinstance(req.get("method"), str):
                response["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in req:
                continue
            else:
                response["id"] = req["id"]
                if req["method"] == "initialize":
                    capabilities = req.get("params", {}).get("capabilities", {})
                    ui = capabilities.get("extensions", {}).get("io.modelcontextprotocol/ui", {})
                    supports_ui = MIME in ui.get("mimeTypes", [])
                response.update(handle(req, supports_ui))
        except json.JSONDecodeError:
            response["error"] = {"code": -32700, "message": "Parse error"}
        except (AttributeError, TypeError, ValueError, OSError):
            response["error"] = {"code": -32603, "message": "Unable to process request"}
        print(json.dumps(response, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
