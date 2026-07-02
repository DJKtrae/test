#!/usr/bin/env python3
"""Export DeerFlow dialogue streams to JSON files.

Run from this repo with the backend environment, for example:

    cd backend
    uv run python ../MyFile/scrip/export_deerflow_dialogues.py
    uv run python ../MyFile/scrip/export_deerflow_dialogues.py --watch
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
except Exception as exc:  # pragma: no cover - exercised by direct user execution
    raise SystemExit(
        "Missing DeerFlow backend dependencies. Run with:\n"
        "  cd backend && uv run python ../MyFile/scrip/export_deerflow_dialogues.py\n"
        f"Import error: {exc}"
    ) from exc


@dataclass(frozen=True)
class DialogueExport:
    thread_id: str
    title: str
    updated_at: str
    source: str
    messages: tuple[dict[str, Any], ...]


def repo_root_from_script() -> Path:
    return Path(__file__).resolve().parents[2]


def content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(parts)
    if content is None:
        return ""
    return str(content)


def role_from_type(message_type: str | None) -> str:
    if message_type in {"human", "user"}:
        return "用户"
    if message_type in {"ai", "assistant"}:
        return "大模型"
    if message_type == "tool":
        return "工具"
    if message_type == "system":
        return "系统"
    return message_type or "其他"


def safe_model_dump(message: Any) -> dict[str, Any]:
    if hasattr(message, "model_dump"):
        try:
            return message.model_dump(mode="json")
        except TypeError:
            return message.model_dump()
        except Exception:
            return {}
    if isinstance(message, dict):
        return message
    return {}


def message_to_record(message: Any, *, index: int, source: str, event: dict[str, Any] | None = None) -> dict[str, Any]:
    raw = safe_model_dump(message)
    message_type = str(raw.get("type") or getattr(message, "type", "") or raw.get("role") or "")
    content = raw.get("content", getattr(message, "content", ""))
    record = {
        "index": index,
        "source": source,
        "role": role_from_type(message_type),
        "type": message_type or None,
        "name": raw.get("name", getattr(message, "name", None)),
        "id": raw.get("id", getattr(message, "id", None)),
        "content_text": content_to_text(content),
        "content": content,
        "additional_kwargs": raw.get("additional_kwargs", getattr(message, "additional_kwargs", None)),
        "response_metadata": raw.get("response_metadata", getattr(message, "response_metadata", None)),
        "usage_metadata": raw.get("usage_metadata", getattr(message, "usage_metadata", None)),
        "tool_calls": raw.get("tool_calls", getattr(message, "tool_calls", None)),
        "tool_call_id": raw.get("tool_call_id", getattr(message, "tool_call_id", None)),
        "raw": raw,
    }
    if event:
        record["event"] = event
    return record


def payload_to_record(payload: dict[str, Any], *, index: int, event: dict[str, Any]) -> dict[str, Any]:
    message_type = str(payload.get("type") or payload.get("role") or "")
    content = payload.get("content", "")
    return {
        "index": index,
        "source": "run_events",
        "role": role_from_type(message_type),
        "type": message_type or None,
        "name": payload.get("name"),
        "id": payload.get("id"),
        "content_text": content_to_text(content),
        "content": content,
        "additional_kwargs": payload.get("additional_kwargs"),
        "response_metadata": payload.get("response_metadata"),
        "usage_metadata": payload.get("usage_metadata"),
        "tool_calls": payload.get("tool_calls"),
        "tool_call_id": payload.get("tool_call_id"),
        "event": event,
        "raw": payload,
    }


def latest_checkpoints(conn: sqlite3.Connection, thread_id: str | None) -> list[tuple[str, str, dict[str, Any]]]:
    rows = conn.execute(
        "select thread_id, type, checkpoint from checkpoints "
        + ("where thread_id = ? " if thread_id else "")
        + "order by thread_id, checkpoint_id",
        (thread_id,) if thread_id else (),
    ).fetchall()
    serializer = JsonPlusSerializer()
    latest_by_thread: dict[str, tuple[str, dict[str, Any]]] = {}
    for tid, checkpoint_type, blob in rows:
        try:
            checkpoint = serializer.loads_typed((checkpoint_type, blob))
        except Exception:
            continue
        ts = str(checkpoint.get("ts") or "")
        current = latest_by_thread.get(tid)
        if current is None or ts >= current[0]:
            latest_by_thread[tid] = (ts, checkpoint)
    return [(tid, ts, checkpoint) for tid, (ts, checkpoint) in sorted(latest_by_thread.items())]


def title_for_thread(conn: sqlite3.Connection, thread_id: str, checkpoint: dict[str, Any]) -> str:
    channel_values = checkpoint.get("channel_values") or {}
    title = channel_values.get("title")
    if isinstance(title, str) and title.strip():
        return title.strip()

    row = conn.execute("select display_name from threads_meta where thread_id = ?", (thread_id,)).fetchone()
    if row and isinstance(row[0], str) and row[0].strip():
        return row[0].strip()
    return "DeerFlow Dialogue"


def dialogues_from_checkpoints(conn: sqlite3.Connection, thread_id: str | None) -> list[DialogueExport]:
    dialogues: list[DialogueExport] = []
    for tid, ts, checkpoint in latest_checkpoints(conn, thread_id):
        channel_values = checkpoint.get("channel_values") or {}
        raw_messages = channel_values.get("messages") or []
        messages = [
            message_to_record(message, index=index, source="checkpoints")
            for index, message in enumerate(raw_messages, start=1)
        ]
        if messages:
            dialogues.append(
                DialogueExport(
                    thread_id=tid,
                    title=title_for_thread(conn, tid, checkpoint),
                    updated_at=ts,
                    source="checkpoints",
                    messages=tuple(messages),
                )
            )
    return dialogues


def dialogues_from_run_events(conn: sqlite3.Connection, thread_id: str | None) -> list[DialogueExport]:
    count = conn.execute("select count(*) from run_events").fetchone()[0]
    if count == 0:
        return []

    query = "select id, thread_id, run_id, seq, category, event_type, created_at, event_metadata, content from run_events"
    params: tuple[str, ...] = ()
    if thread_id:
        query += " where thread_id = ?"
        params = (thread_id,)
    query += " order by thread_id, seq"

    messages_by_thread: dict[str, list[dict[str, Any]]] = {}
    updated_by_thread: dict[str, str] = {}
    for event_id, tid, run_id, seq, category, event_type, created_at, event_metadata, content in conn.execute(query, params):
        event = {
            "id": event_id,
            "run_id": run_id,
            "seq": seq,
            "category": category,
            "event_type": event_type,
            "created_at": created_at,
            "metadata": json.loads(event_metadata) if isinstance(event_metadata, str) else event_metadata,
        }
        try:
            payload = json.loads(content)
        except Exception:
            payload = {"type": "event", "content": content}
        record = payload_to_record(payload, index=len(messages_by_thread.get(tid, [])) + 1, event=event)
        messages_by_thread.setdefault(tid, []).append(record)
        updated_by_thread[tid] = str(created_at or "")

    dialogues: list[DialogueExport] = []
    for tid, messages in sorted(messages_by_thread.items()):
        title_row = conn.execute("select display_name from threads_meta where thread_id = ?", (tid,)).fetchone()
        title = title_row[0] if title_row and title_row[0] else "DeerFlow Dialogue"
        dialogues.append(
            DialogueExport(
                thread_id=tid,
                title=str(title),
                updated_at=updated_by_thread.get(tid, ""),
                source="run_events",
                messages=tuple(messages),
            )
        )
    return dialogues


def safe_filename(text: str) -> str:
    text = re.sub(r"[\\/:*?\"<>|]+", "-", text).strip()
    text = re.sub(r"\s+", "-", text)
    return text[:80].strip("-") or "dialogue"


def render_json(dialogue: DialogueExport) -> str:
    payload = {
        "thread_id": dialogue.thread_id,
        "title": dialogue.title,
        "updated_at": dialogue.updated_at,
        "source": dialogue.source,
        "message_count": len(dialogue.messages),
        "messages": list(dialogue.messages),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n"


def write_if_changed(path: Path, text: str) -> bool:
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    if hashlib.sha256(old.encode("utf-8")).digest() == hashlib.sha256(text.encode("utf-8")).digest():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def export_dialogues(db_path: Path, out_dir: Path, thread_id: str | None) -> list[Path]:
    conn = sqlite3.connect(str(db_path))
    try:
        dialogues = dialogues_from_run_events(conn, thread_id) or dialogues_from_checkpoints(conn, thread_id)
    finally:
        conn.close()

    changed: list[Path] = []
    for dialogue in dialogues:
        filename = f"{safe_filename(dialogue.title)}-{dialogue.thread_id[:16]}.json"
        path = out_dir / filename
        if write_if_changed(path, render_json(dialogue)):
            changed.append(path)
    return changed


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    parser = argparse.ArgumentParser(description="Export full DeerFlow dialogue streams to JSON.")
    parser.add_argument("--db", type=Path, default=root / "backend/.deer-flow/data/deerflow.db", help="Path to DeerFlow sqlite database.")
    parser.add_argument("--out", type=Path, default=root / "MyFile/docs/对话", help="JSON output directory.")
    parser.add_argument("--thread-id", help="Export one thread only.")
    parser.add_argument("--watch", action="store_true", help="Keep polling and update Markdown files.")
    parser.add_argument("--interval", type=float, default=3.0, help="Watch polling interval in seconds.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    if not args.db.is_file():
        print(f"Database not found: {args.db}", file=sys.stderr)
        return 2

    while True:
        changed = export_dialogues(args.db, args.out, args.thread_id)
        if changed:
            for path in changed:
                print(f"wrote {path}")
        elif not args.watch:
            print(f"no changes; output directory: {args.out}")

        if not args.watch:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
