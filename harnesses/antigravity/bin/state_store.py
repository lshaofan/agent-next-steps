#!/usr/bin/env python3
"""
Process-safe persistent state store for the agent-next-steps Antigravity harness.
Shared between the MCP server (bin/server.py) and lifecycle hooks (hooks/lifecycle.py).
Uses Python 3 standard library only (cross-platform: macOS, Linux, Windows).
"""

import hashlib
import json
import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None  # type: ignore[assignment]

DEFAULT_DATA_DIR = Path.home() / ".gemini" / "antigravity" / "plugin_data" / "next-steps"
MAX_BATCHES = 500
PENDING_TTL_SECONDS = 30.0
TAG_DISALLOWED_CHARS = ("，", "。", "：", ":", "、", "`", ".", ",", ";")


def resolve_data_dir(data_dir: Optional[str] = None) -> Path:
    raw = data_dir or os.environ.get("PLUGIN_DATA") or str(DEFAULT_DATA_DIR)
    p = Path(raw).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p


def normalize_items(raw_items: Any) -> List[Dict[str, str]]:
    if not isinstance(raw_items, list):
        return []
    result: List[Dict[str, str]] = []
    seen = set()
    for entry in raw_items:
        prompt = ""
        tag = ""
        if isinstance(entry, str):
            prompt = entry.strip()
        elif isinstance(entry, dict):
            prompt = str(entry.get("prompt") or entry.get("text") or "").strip()
            tag = str(entry.get("tag") or entry.get("label") or "").strip()
        if not prompt or prompt in seen:
            continue
        seen.add(prompt)
        # Drop verbose or sentence-like tags so cards stay clean and non-repetitive.
        if len(tag) > 12 or any(ch in tag for ch in TAG_DISALLOWED_CHARS):
            tag = ""
        item: Dict[str, str] = {"prompt": prompt}
        if tag:
            item["tag"] = tag
        result.append(item)
        if len(result) >= 3:
            break
    return result


def compute_items_hash(items: List[Dict[str, str]]) -> str:
    prompts = [str(it.get("prompt") or "").strip() for it in items if isinstance(it, dict)]
    joined = "\n".join(p for p in prompts if p)
    if not joined:
        return ""
    return hashlib.sha1(joined.encode("utf-8")).hexdigest()[:12]


def _default_state() -> Dict[str, Any]:
    return {
        "conversations": {},
        "batches": {},
        "pendingBindings": [],
    }


@contextmanager
def _locked_state(data_dir: Path, write: bool = True) -> Iterator[Dict[str, Any]]:
    lock_path = data_dir / "state.lock"
    state_path = data_dir / "state.json"
    with open(lock_path, "a+", encoding="utf-8") as lock_file:
        if fcntl is not None:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        try:
            state = _default_state()
            if state_path.is_file():
                try:
                    loaded = json.loads(state_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        state["conversations"] = loaded.get("conversations") or {}
                        state["batches"] = loaded.get("batches") or {}
                        state["pendingBindings"] = loaded.get("pendingBindings") or []
                except Exception:
                    state = _default_state()
            yield state
            if write:
                _prune_state(state)
                tmp_path = data_dir / f"state.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp"
                tmp_path.write_text(
                    json.dumps(state, ensure_ascii=False, separators=(",", ":")),
                    encoding="utf-8",
                )
                os.replace(tmp_path, state_path)
        finally:
            if fcntl is not None:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _prune_state(state: Dict[str, Any]) -> None:
    now = time.time()
    pending = state.get("pendingBindings") or []
    state["pendingBindings"] = [
        p
        for p in pending
        if isinstance(p, dict) and now - float(p.get("ts") or 0) <= PENDING_TTL_SECONDS
    ][-20:]

    batches = state.get("batches") or {}
    if len(batches) > MAX_BATCHES:
        ordered = sorted(
            batches.items(),
            key=lambda kv: float((kv[1] or {}).get("createdAt") or 0),
        )
        for old_id, _ in ordered[: len(batches) - MAX_BATCHES]:
            batches.pop(old_id, None)


def _expire_conversation_batches(state: Dict[str, Any], conversation_id: str) -> None:
    if not conversation_id:
        return
    batches = state["batches"]
    for batch in batches.values():
        if (
            isinstance(batch, dict)
            and batch.get("conversationId") == conversation_id
            and batch.get("status") == "active"
        ):
            batch["status"] = "expired"
    conv = state["conversations"].get(conversation_id)
    if isinstance(conv, dict):
        conv["activeBatchId"] = None


def on_user_turn_start(data_dir: Path, conversation_id: str) -> None:
    if not conversation_id:
        return
    with _locked_state(data_dir, write=True) as state:
        convs = state["conversations"]
        conv = convs.get(conversation_id)
        if not isinstance(conv, dict):
            conv = {"turnSeq": 0, "activeBatchId": None}
            convs[conversation_id] = conv
        conv["turnSeq"] = int(conv.get("turnSeq") or 0) + 1
        conv["updatedAt"] = time.time()
        _expire_conversation_batches(state, conversation_id)


def record_pending_binding(data_dir: Path, conversation_id: str, items_hash: str) -> None:
    if not conversation_id:
        return
    now = time.time()
    with _locked_state(data_dir, write=True) as state:
        convs = state["conversations"]
        conv = convs.get(conversation_id)
        if not isinstance(conv, dict):
            conv = {"turnSeq": 1, "activeBatchId": None}
            convs[conversation_id] = conv
        state["pendingBindings"].append(
            {
                "conversationId": conversation_id,
                "itemsHash": items_hash,
                "turnSeq": int(conv.get("turnSeq") or 1),
                "ts": now,
            }
        )


def create_batch(data_dir: Path, items: List[Dict[str, str]]) -> Tuple[str, Optional[str]]:
    now = time.time()
    items_hash = compute_items_hash(items)
    batch_id = f"b_{int(now * 1000)}_{uuid.uuid4().hex[:8]}"

    with _locked_state(data_dir, write=True) as state:
        pending = [
            p
            for p in (state.get("pendingBindings") or [])
            if isinstance(p, dict) and now - float(p.get("ts") or 0) <= PENDING_TTL_SECONDS
        ]
        matched_idx: Optional[int] = None
        if items_hash:
            for idx in range(len(pending) - 1, -1, -1):
                if pending[idx].get("itemsHash") == items_hash:
                    matched_idx = idx
                    break
        if matched_idx is None:
            recent = [idx for idx, p in enumerate(pending) if now - float(p.get("ts") or 0) <= 5.0]
            if len(recent) == 1:
                matched_idx = recent[0]

        conv_id: Optional[str] = None
        turn_seq = 0
        if matched_idx is not None:
            entry = pending.pop(matched_idx)
            conv_id = str(entry.get("conversationId") or "") or None
            turn_seq = int(entry.get("turnSeq") or 0)
        state["pendingBindings"] = pending

        if conv_id:
            _expire_conversation_batches(state, conv_id)
            convs = state["conversations"]
            conv = convs.get(conv_id)
            if not isinstance(conv, dict):
                conv = {"turnSeq": max(turn_seq, 1), "activeBatchId": batch_id}
                convs[conv_id] = conv
            else:
                turn_seq = max(turn_seq, int(conv.get("turnSeq") or 1))
                conv["turnSeq"] = turn_seq
                conv["activeBatchId"] = batch_id

        state["batches"][batch_id] = {
            "conversationId": conv_id,
            "turnSeq": turn_seq,
            "status": "active",
            "createdAt": now,
        }
    return batch_id, conv_id


def get_batch_state(data_dir: Path, batch_id: str) -> Dict[str, Any]:
    if not batch_id:
        return {"batchId": "", "status": "expired"}
    with _locked_state(data_dir, write=False) as state:
        batch = state["batches"].get(batch_id)
        if not isinstance(batch, dict):
            return {"batchId": batch_id, "status": "expired"}
        status = str(batch.get("status") or "expired")
        if status == "active":
            conv_id = batch.get("conversationId")
            if conv_id:
                conv = state["conversations"].get(conv_id)
                if isinstance(conv, dict):
                    if conv.get("activeBatchId") != batch_id or int(
                        conv.get("turnSeq") or 0
                    ) != int(batch.get("turnSeq") or 0):
                        status = "expired"
        return {
            "batchId": batch_id,
            "status": status,
        }


def mark_batch_used(
    data_dir: Path, batch_id: str, selected_index: Optional[int] = None
) -> Dict[str, Any]:
    if not batch_id:
        return {"batchId": "", "status": "used"}
    with _locked_state(data_dir, write=True) as state:
        batch = state["batches"].get(batch_id)
        if isinstance(batch, dict):
            batch["status"] = "used"
            batch["usedAt"] = time.time()
            if selected_index is not None:
                batch["selectedIndex"] = selected_index
            conv_id = batch.get("conversationId")
            if conv_id:
                conv = state["conversations"].get(conv_id)
                if isinstance(conv, dict) and conv.get("activeBatchId") == batch_id:
                    conv["activeBatchId"] = None
        else:
            state["batches"][batch_id] = {
                "conversationId": None,
                "turnSeq": 0,
                "status": "used",
                "createdAt": time.time(),
                "usedAt": time.time(),
            }
    return {"batchId": batch_id, "status": "used"}
