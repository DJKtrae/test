#!/usr/bin/env python3
"""Convert exported DeerFlow dialogue JSON into SkillX trajectory JSONL."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from skillx_trajectory_preprocess import (
    compact_task,
    content_text,
    generalize_text,
    normalize_tool_call,
    preprocess_task_history,
    role_of,
)


def raw_task_history(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    task = ""
    history: list[dict[str, Any]] = []

    for message in messages:
        role = role_of(message)
        text = content_text(message)
        if role == "user" and not task and text.strip():
            task = text.strip()

        step: dict[str, Any] = {
            "role": role,
            "content": text,
        }
        tool_calls = [
            normalized
            for call in (message.get("tool_calls") or [])
            if (normalized := normalize_tool_call(call)) is not None
        ]
        if tool_calls:
            step["tool_calls"] = tool_calls
        tool_call_id = message.get("tool_call_id")
        if tool_call_id:
            step["id"] = str(tool_call_id)
        name = message.get("name")
        if name:
            step["name"] = str(name)
        history.append(step)

    return task, history


def dialogue_to_trajectory(
    dialogue: dict[str, Any],
    *,
    reward: float | None = None,
    preprocess_mode: str = "raw",
    max_tool_chars: int = 900,
    compact_success: bool = False,
    domain_summary: bool = False,
) -> dict[str, Any]:
    if domain_summary:
        preprocess_mode = "projected"
    elif compact_success and preprocess_mode == "raw":
        preprocess_mode = "compact"

    thread_id = str(dialogue.get("thread_id") or "")
    messages = dialogue.get("messages") if isinstance(dialogue.get("messages"), list) else []
    task, task_history = raw_task_history(messages)
    preprocess_metadata: dict[str, Any] = {"preprocess_mode": "raw"}

    preprocessed = preprocess_task_history(
        task=task,
        messages=messages,
        mode=preprocess_mode,
        max_tool_chars=max_tool_chars,
    )
    if preprocessed is not None:
        task_history = preprocessed.task_history
        preprocess_metadata = preprocessed.metadata
        user_task = compact_task(task or str(dialogue.get("title") or ""))
        title = generalize_text(str(dialogue.get("title") or ""))
    else:
        user_task = task or str(dialogue.get("title") or "")
        title = dialogue.get("title")

    trajectory = {
        "trajectory_id": thread_id or str(dialogue.get("title") or "deerflow-dialogue"),
        "task_id": thread_id,
        "benchmark": "deerflow-aeromagnetic",
        "user_task": user_task,
        "task_history": task_history,
        "reward": 1.0 if reward is None else reward,
        "metadata": {
            "source": "deerflow_dialogue_export",
            "title": title,
            "updated_at": dialogue.get("updated_at"),
            "message_count": dialogue.get("message_count"),
            **preprocess_metadata,
        },
    }
    if preprocess_metadata.get("step_windows"):
        trajectory["exp_metadata"] = {
            "skillx_preprocess": {
                "mode": preprocess_metadata.get("preprocess_mode"),
                "step_windows": preprocess_metadata["step_windows"],
            }
        }
    return trajectory


def reward_from_summary(summary_path: Path | None, thread_id: str) -> float | None:
    if summary_path is None or not summary_path.is_file():
        return None
    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    for item in payload.get("results") or []:
        if item.get("thread_id") == thread_id:
            return 1.0 if item.get("success") else 0.0
    return None


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert DeerFlow dialogue export JSON to SkillX trajectory JSONL.")
    parser.add_argument("dialogues", nargs="+", type=Path)
    parser.add_argument("--summary", type=Path, help="Optional A/B summary JSON for success-derived reward.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--preprocess-mode", choices=("raw", "compact", "projected"), default="raw")
    parser.add_argument("--compact-success-trajectory", action="store_true", help="Deprecated alias for --preprocess-mode compact.")
    parser.add_argument("--domain-summary-trajectory", action="store_true", help="Deprecated alias for --preprocess-mode projected.")
    parser.add_argument("--max-tool-chars", type=int, default=900)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    preprocess_mode = args.preprocess_mode
    if args.domain_summary_trajectory:
        preprocess_mode = "projected"
    elif args.compact_success_trajectory and preprocess_mode == "raw":
        preprocess_mode = "compact"

    args.out.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for path in args.dialogues:
        dialogue = json.loads(path.read_text(encoding="utf-8"))
        thread_id = str(dialogue.get("thread_id") or "")
        trajectory = dialogue_to_trajectory(
            dialogue,
            reward=reward_from_summary(args.summary, thread_id),
            preprocess_mode=preprocess_mode,
            max_tool_chars=args.max_tool_chars,
        )
        lines.append(json.dumps(trajectory, ensure_ascii=False))
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out} trajectories={len(lines)} preprocess_mode={preprocess_mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
