#!/usr/bin/env python3
"""End-to-end tests for the Antigravity harness in agent-next-steps."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HARNESS_ROOT = REPO_ROOT / "harnesses" / "antigravity"
SERVER_PY = HARNESS_ROOT / "bin" / "server.py"
HOOK_PY = HARNESS_ROOT / "hooks" / "lifecycle.py"


def main() -> None:
    tmp = tempfile.mkdtemp(prefix="agent-next-steps-test-")
    try:
        env = os.environ.copy()
        env["PLUGIN_DATA"] = tmp

        def run_hook(payload):
            proc = subprocess.run(
                [sys.executable, str(HOOK_PY)],
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                env=env,
                check=True,
            )
            return json.loads(proc.stdout.strip())

        assert (
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "conv-A",
                    "invocationNum": 0,
                }
            )
            == {}
        )
        assert run_hook(
            {
                "hookEventName": "PreToolUse",
                "conversationId": "conv-A",
                "toolCall": {
                    "name": "mcp_next-steps_next-steps_suggest_next_steps",
                    "args": {
                        "items": [
                            {"tag": "Verify", "prompt": "Run the test suite now"},
                            {
                                "tag": "This sentence is way too long to be a tag.",
                                "prompt": "Review the diff before committing",
                            },
                        ]
                    },
                },
            }
        ) == {"decision": "allow"}

        server = subprocess.Popen(
            [sys.executable, str(SERVER_PY), f"--data-dir={tmp}"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        assert server.stdin and server.stdout

        def rpc(msg):
            server.stdin.write(json.dumps(msg) + "\n")
            server.stdin.flush()
            return json.loads(server.stdout.readline())

        init_res = rpc(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26"},
            }
        )
        assert init_res["result"]["serverInfo"]["name"] == "next-steps"

        tools = {
            t["name"]: t
            for t in rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})[
                "result"
            ]["tools"]
        }
        assert tools["suggest_next_steps"]["_meta"]["ui"]["resourceUri"] == "ui://next-steps/chips.html"
        assert tools["app_get_batch_state"]["_meta"]["ui"]["visibility"] == ["app"]
        assert tools["app_mark_batch_used"]["_meta"]["ui"]["visibility"] == ["app"]

        res_html = rpc(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "resources/read",
                "params": {"uri": "ui://next-steps/chips.html"},
            }
        )["result"]["contents"][0]
        assert res_html["mimeType"] == "text/html;profile=mcp-app"
        assert "<!doctype html>" in res_html["text"]

        call_res = rpc(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "suggest_next_steps",
                    "arguments": {
                        "items": [
                            {"tag": "Verify", "prompt": "Run the test suite now"},
                            {
                                "tag": "This sentence is way too long to be a tag.",
                                "prompt": "Review the diff before committing",
                            },
                        ]
                    },
                },
            }
        )["result"]["structuredContent"]
        batch_a1 = call_res["batchId"]
        assert batch_a1.startswith("b_")
        assert call_res["items"][0]["tag"] == "Verify"
        assert "tag" not in call_res["items"][1]

        # Same turn follow-up invocation (invocationNum=1) must NOT expire active cards.
        assert (
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "conv-A",
                    "invocationNum": 1,
                }
            )
            == {}
        )
        st = rpc(
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "app_get_batch_state", "arguments": {"batchId": batch_a1}},
            }
        )["result"]["structuredContent"]
        assert st["status"] == "active"

        # Another conversation starting a turn must NOT expire conv-A's cards.
        assert (
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "conv-B",
                    "invocationNum": 0,
                }
            )
            == {}
        )
        st = rpc(
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "app_get_batch_state", "arguments": {"batchId": batch_a1}},
            }
        )["result"]["structuredContent"]
        assert st["status"] == "active"

        # User sends a custom reply in conv-A (invocationNum=0) -> batch_a1 expires.
        assert (
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "conv-A",
                    "invocationNum": 0,
                }
            )
            == {}
        )
        st = rpc(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "app_get_batch_state", "arguments": {"batchId": batch_a1}},
            }
        )["result"]["structuredContent"]
        assert st["status"] == "expired"

        # New batch clicked -> persists as used.
        batch_a2 = rpc(
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {
                    "name": "suggest_next_steps",
                    "arguments": {"items": [{"prompt": "Deploy v1.2.0"}]},
                },
            }
        )["result"]["structuredContent"]["batchId"]
        rpc(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {
                    "name": "app_mark_batch_used",
                    "arguments": {"batchId": batch_a2, "selectedIndex": 0},
                },
            }
        )
        st = rpc(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": "app_get_batch_state", "arguments": {"batchId": batch_a2}},
            }
        )["result"]["structuredContent"]
        assert st["status"] == "used"

        # Legacy / unknown batch defaults to expired.
        st = rpc(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "app_get_batch_state", "arguments": {"batchId": "legacy_old"}},
            }
        )["result"]["structuredContent"]
        assert st["status"] == "expired"

        server.stdin.close()
        server.wait(timeout=5)
        assert server.returncode == 0
        print("All Antigravity harness tests passed!")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
