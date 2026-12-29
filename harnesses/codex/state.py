"""Keep only the latest card state per Codex thread, never the conversation text."""

import fcntl
import hashlib
import os
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path


def uptime_ns():
    # On macOS Python 3.9, monotonic_ns() has a process-local origin.
    return time.clock_gettime_ns(time.CLOCK_MONOTONIC)


def data_dir():
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    folder = home / "agent-next-steps"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def turn_file(thread):
    return data_dir() / (hashlib.sha256(thread.encode()).hexdigest() + ".turn")


def current_turn(thread):
    with turn_file(thread).open(encoding="utf-8") as pointer:
        fcntl.flock(pointer, fcntl.LOCK_SH)
        return pointer.read().partition("\n")[2]


def publish_turn(thread, turn, started):
    # Keep the lock local to this thread and release it before waiting for
    # SQLite. A delayed hook cannot overwrite a newer turn on resumption.
    with turn_file(thread).open("a+", encoding="utf-8") as pointer:
        fcntl.flock(pointer, fcntl.LOCK_EX)
        pointer.seek(0)
        previous = pointer.readline().strip()
        # Use a monotonic clock across processes. Ignore pre-reboot values
        # that exceed the current uptime.
        if previous.isdigit() and started < int(previous) <= uptime_ns():
            return False
        pointer.seek(0)
        pointer.truncate()
        pointer.write(f"{started}\n{turn or ''}")
        pointer.flush()
        return True


@contextmanager
def database():
    folder = data_dir()
    with closing(sqlite3.connect(folder / "cards.sqlite3", timeout=1)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS cards (
            thread TEXT PRIMARY KEY, turn TEXT, batch TEXT, status TEXT, updated INTEGER
        )""")
        yield db


def start_turn(thread, turn):
    started = uptime_ns()
    if not publish_turn(thread, turn, started):
        return
    now = int(time.time())
    with database() as db:
        db.execute("DELETE FROM cards WHERE updated < ?", (now - 30 * 86400,))
        if current_turn(thread) == (turn or ""):
            db.execute("INSERT OR REPLACE INTO cards VALUES (?, ?, NULL, 'expired', ?)",
                       (thread, turn, now))


def new_batch(thread, turn):
    if not turn or current_turn(thread) != turn:
        return None
    batch = uuid.uuid4().hex
    with database() as db:
        changed = db.execute(
            """UPDATE cards SET batch = ?, status = 'active', updated = ?
               WHERE thread = ? AND turn = ?""",
            (batch, int(time.time()), thread, turn),
        ).rowcount
        return batch if changed else None


def batch_status(thread, batch, mark_used=False):
    turn = current_turn(thread)
    with database() as db:
        if mark_used:
            db.execute(
                "UPDATE cards SET status = 'used' WHERE thread = ? AND batch = ? AND turn = ? AND status = 'active'",
                (thread, batch, turn),
            )
        row = db.execute(
            "SELECT status FROM cards WHERE thread = ? AND batch = ? AND turn = ?",
            (thread, batch, turn),
        ).fetchone()
        return row[0] if row else "expired"
