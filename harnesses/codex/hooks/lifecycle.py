"""Expire cards on user input. Never change the prompt or block submission."""

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reply_order import REPLY_ORDER
from state import start_turn

CONTEXT = (
    "Next Steps: Use suggest_next_steps when substantial work has a useful optional follow-up "
    "or a real choice. Offer 1–2 concise prompts in the user's language, most useful first. "
    "Skip simple answers, structured-output tasks and turns with nothing left to suggest. "
    "Finish authorized work first. Suggestions are never authorization. "
    f"{REPLY_ORDER}"
)


def handle(event):
    if not isinstance(event, dict) or event.get("hook_event_name") != "UserPromptSubmit":
        return {}
    thread = event.get("session_id")
    if not isinstance(thread, str) or not thread.strip():
        return {}
    turn = event.get("turn_id")
    start_turn(thread, turn if isinstance(turn, str) else None)
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": CONTEXT}}


if __name__ == "__main__":
    try:
        print(json.dumps(handle(json.load(sys.stdin))))
    except (ValueError, OSError, sqlite3.Error):
        print("{}")
