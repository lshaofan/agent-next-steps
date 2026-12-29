"""Exercise the Codex adapter via its installer, stdio MCP and hook commands."""

import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "harnesses" / "codex"
MIME = "text/html;profile=mcp-app"
ITEMS = [{"prompt": "检查本次改动", "tag": "检查"}, {"prompt": "运行定向测试"}]


class CodexTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="codex home ")
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.env = dict(os.environ, CODEX_HOME=folder.name, PLUGIN_ROOT=str(PLUGIN))

    def test_install(self):
        if not shutil.which("codex"):
            self.skipTest("Codex CLI unavailable")
        for _ in range(2):
            subprocess.run([ROOT / "install.sh", "codex"], cwd=self.home, env=self.env,
                           stdout=subprocess.PIPE, check=True)
        plugins = subprocess.check_output(
            ["codex", "plugin", "list", "--marketplace", "agent-next-steps", "--json"],
            cwd=self.home, env=self.env, text=True,
        )
        installed, = json.loads(plugins)["installed"]
        self.assertEqual(installed["pluginId"], "next-steps@agent-next-steps")
        self.assertTrue(installed["enabled"])
        cached = self.home / "plugins/cache/agent-next-steps/next-steps" / installed["version"]
        for file in [".mcp.json", "reply_order.py", "server.py", "state.py", "hooks/lifecycle.py", "ui/app.html"]:
            self.assertEqual((cached / file).read_bytes(), (PLUGIN / file).read_bytes())

    def submit(self, thread, turn="turn-1"):
        config = json.loads((PLUGIN / "hooks/hooks.json").read_text())
        command = config["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
        event = {"hook_event_name": "UserPromptSubmit", "session_id": thread,
                 "turn_id": turn, "prompt": "Private input"}
        output = subprocess.check_output(["sh", "-c", command], cwd=self.home, env=self.env,
                                         input=json.dumps(event), text=True)
        return json.loads(output)

    def request(self, method, ui=True, **params):
        config = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]["next-steps"]
        caps = {"extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": [MIME]}}} if ui else {}
        messages = [
            {"id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": caps}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": method, "params": params},
        ]
        raw = "".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in messages)
        stdout = subprocess.check_output([config["command"], *config["args"]],
                                         cwd=PLUGIN / config["cwd"], env=self.env,
                                         input=raw, text=True, timeout=10)
        init, reply = map(json.loads, stdout.splitlines())
        self.assertIn("tools", init["result"]["capabilities"])
        self.assertEqual(reply["id"], 2)
        return reply["result"]

    def suggest(self, thread, ui=True, items=ITEMS, turn="turn-1"):
        return self.request("tools/call", ui=ui, name="suggest_next_steps",
                            arguments={"items": items}, _meta={"threadId": thread, "turnId": turn})

    def status(self, thread, batch, used=False):
        tool = "app_mark_batch_used" if used else "app_get_batch_state"
        return self.request("tools/call", name=tool, arguments={"batchId": batch},
                            _meta={"threadId": thread})["structuredContent"]["status"]

    def test_card_resource(self):
        tools = {t["name"]: t for t in self.request("tools/list")["tools"]}
        uri = tools["suggest_next_steps"]["_meta"]["ui"]["resourceUri"]
        self.assertEqual(tools["app_mark_batch_used"]["_meta"]["ui"]["visibility"], ["app"])
        resource, = self.request("resources/read", uri=uri)["contents"]
        self.assertEqual(resource["mimeType"], MIME)
        self.assertEqual(resource["text"], (ROOT / "harnesses/antigravity/ui/app.html").read_text())
        self.assertIn("suggest_next_steps", self.submit("A")["hookSpecificOutput"]["additionalContext"])
        cards = self.suggest("A")["structuredContent"]
        self.assertEqual(cards["mode"], "cards")
        self.assertEqual(cards["items"], ITEMS)
        self.assertTrue(cards["verifyBeforeSend"])
        self.assertEqual(self.status("A", cards["batchId"]), "active")

    def test_answer_before_cards(self):
        guidance = self.submit("A")["hookSpecificOutput"]["additionalContext"]
        tools = {t["name"]: t for t in self.request("tools/list")["tools"]}
        for instruction in (guidance, tools["suggest_next_steps"]["description"]):
            with self.subTest(instruction=instruction):
                self.assertIn("complete answer", instruction)
                self.assertIn("commentary", instruction)
                self.assertIn("last tool", instruction)
                self.assertIn("no further text", instruction)
                self.assertNotIn("before the final answer", instruction)
        result = self.suggest("A")
        self.assertEqual(result["structuredContent"]["mode"], "cards")
        self.assertEqual(result["structuredContent"]["items"], ITEMS)
        confirmation = result["content"][0]["text"]
        self.assertIn("no further text", confirmation)
        for item in ITEMS:
            self.assertNotIn(item["prompt"], confirmation)

    def test_text_fallback(self):
        self.assertNotIn("batchId", self.suggest("no-hook")["structuredContent"])
        self.submit("A")
        reply = self.suggest("A", ui=False)
        self.assertEqual(reply["structuredContent"]["mode"], "text")
        self.assertIn("Append only", reply["content"][0]["text"])
        self.assertNotIn("no further text", reply["content"][0]["text"])
        for item in ITEMS:
            self.assertIn(item["prompt"], reply["content"][0]["text"])
        self.assertNotIn("batchId", self.suggest(None)["structuredContent"])
        self.assertEqual(self.submit(""), {})

    def test_unverifiable_state_is_not_an_expiration(self):
        self.submit("A")
        card = self.suggest("A")["structuredContent"]["batchId"]
        reply = self.request("tools/call", name="app_get_batch_state", arguments={"batchId": card})
        self.assertTrue(reply.get("isError"))
        self.assertEqual(self.status("A", card), "active")

    def test_invalid_items(self):
        self.submit("A")
        for items in ([], [{"prompt": " "}], ITEMS * 2, [{"prompt": 42}]):
            self.assertTrue(self.suggest("A", items=items)["isError"])

    def test_same_prompts_in_distinct_threads_and_restart(self):
        self.submit("A")
        self.submit("B")
        a = self.suggest("A")["structuredContent"]["batchId"]
        b = self.suggest("B")["structuredContent"]["batchId"]
        self.assertEqual(self.status("A", b, used=True), "expired")
        self.assertEqual(self.status("A", a), "active")
        self.submit("A", "turn-2")
        self.assertEqual(self.status("A", a), "expired")
        self.assertEqual(self.status("B", b), "active")
        self.assertEqual(self.status("B", b, used=True), "used")
        self.assertEqual(self.status("B", b), "used")

    def test_codex_turn_metadata_and_missing_turn(self):
        self.submit("A")
        args = {"items": ITEMS}
        meta = {"threadId": "A", "x-codex-turn-metadata": {"turn_id": "turn-1"}}
        card = self.request("tools/call", name="suggest_next_steps", arguments=args,
                            _meta=meta)["structuredContent"]
        self.assertEqual(card["mode"], "cards")
        self.assertNotIn("batchId", self.suggest("A", turn=None)["structuredContent"])
        self.assertEqual(self.status("A", card["batchId"]), "active")
        self.submit("A", None)
        self.assertNotIn("batchId", self.suggest("A")["structuredContent"])
        self.assertEqual(self.status("A", card["batchId"]), "expired")

    def test_manual_input_after_monotonic_clock_reset(self):
        self.submit("A")
        card = self.suggest("A")["structuredContent"]["batchId"]
        # Simulate a previous boot with a longer uptime.
        pointer, = (self.home / "agent-next-steps").glob("*.turn")
        timestamp, turn = pointer.read_text().split("\n", 1)
        pointer.write_text(f"{int(timestamp) + 3600 * 10**9}\n{turn}")
        self.submit("A", "turn-2")
        self.assertEqual(self.status("A", card), "expired")
        self.assertEqual(self.suggest("A", turn="turn-2")["structuredContent"]["mode"], "cards")

    def test_manual_input_during_write_contention(self):
        self.submit("A")
        card = self.suggest("A")["structuredContent"]["batchId"]
        db = sqlite3.connect(self.home / "agent-next-steps/cards.sqlite3")
        self.addCleanup(db.close)
        db.execute("BEGIN IMMEDIATE")
        self.assertEqual(self.submit("A", "turn-2"), {})
        db.rollback()
        self.assertEqual(self.status("A", card), "expired")
        self.assertNotIn("batchId", self.suggest("A")["structuredContent"])
        self.submit("A", "turn-3")
        self.assertIn("batchId", self.suggest("A", turn="turn-3")["structuredContent"])

    def test_late_tool_call_cannot_replace_current_cards(self):
        self.submit("A")
        self.submit("A", "turn-2")
        current = self.suggest("A", turn="turn-2")["structuredContent"]["batchId"]
        self.assertNotIn("batchId", self.suggest("A")["structuredContent"])
        self.assertEqual(self.status("A", current), "active")


if __name__ == "__main__":
    unittest.main(verbosity=2)
