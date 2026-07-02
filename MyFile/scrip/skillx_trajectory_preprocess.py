#!/usr/bin/env python3
"""Preprocess DeerFlow dialogue traces before SkillX extraction."""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from typing import Any

ROLE_MAP = {
    "用户": "user",
    "大模型": "assistant",
    "工具": "tool",
    "系统": "system",
    "human": "user",
    "ai": "assistant",
    "assistant": "assistant",
    "tool": "tool",
    "system": "system",
}

CORE_TOOL_NAMES = {
    "bash",
    "write_file",
    "aeromagnetic_interpolate",
    "aeromagnetic_filter",
    "aeromagnetic_plot",
}

AEROMAGNETIC_TOOL_NAMES = {
    "aeromagnetic_interpolate",
    "aeromagnetic_filter",
    "aeromagnetic_plot",
}

RELEVANT_COLUMNS = (
    "X",
    "Y",
    "Mag0",
    "MagDC",
    "MagComp0",
    "MagCompFilter0",
    "Rb_Comp",
    "Rb_Comp_Filter",
)


@dataclass
class PreprocessResult:
    task_history: list[dict[str, Any]]
    metadata: dict[str, Any]


def content_text(message: dict[str, Any]) -> str:
    text = message.get("content_text")
    if isinstance(text, str):
        return text
    content = message.get("content")
    if isinstance(content, str):
        return content
    return "" if content is None else str(content)


def role_of(message: dict[str, Any]) -> str:
    role = ROLE_MAP.get(str(message.get("role") or message.get("type") or ""), "user")
    if role == "user" and content_text(message).startswith("<system-reminder>"):
        return "system"
    return role


def truncate_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 32].rstrip() + "\n[trajectory content truncated]"


def json_content(value: Any) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        return None
    try:
        parsed = json.loads(value)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


def normalize_tool_call(call: Any) -> dict[str, Any] | None:
    if not isinstance(call, dict):
        return None
    name = call.get("name")
    if not name and isinstance(call.get("function"), dict):
        name = call["function"].get("name")
    if not name:
        return None

    args = call.get("args")
    if args is None:
        args = call.get("arguments")
    if args is None and isinstance(call.get("function"), dict):
        args = call["function"].get("arguments")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except Exception:
            args = {"raw": args}
    if not isinstance(args, dict):
        args = {"value": args}

    return {
        "id": str(call.get("id") or call.get("tool_call_id") or ""),
        "name": str(name),
        "arguments": args,
        "requestor": "assistant",
    }


def generalize_text(text: str) -> str:
    normalized = text
    output_path_patterns = [
        (
            r"/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic/Output/skillx_[^\s\"'，,)\]]*/([^/\s\"'，,)\]]+)",
            r"<PROJECT_OUTPUT_RUN>/\1",
        ),
        (
            r"/mnt/agent-a/deerflow/MyFile/modules/aeromagnetic/Output/skillx_[^\s\"'，,)\]]*/([^/\s\"'，,)\]]+)",
            r"<SANDBOX_OUTPUT_RUN>/\1",
        ),
        (
            r"MyFile/modules/aeromagnetic/Output/skillx_[^\s\"'，,)\]]*/([^/\s\"'，,)\]]+)",
            r"MyFile/modules/aeromagnetic/Output/<RUN_DIR>/\1",
        ),
        (
            r"Output/skillx_[^\s\"'，,)\]]*/([^/\s\"'，,)\]]+)",
            r"Output/<RUN_DIR>/\1",
        ),
    ]
    for pattern, replacement in output_path_patterns:
        normalized = re.sub(pattern, replacement, normalized)

    replacements = [
        (r"/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic/Input/补偿-滤波_2\.1-2\.8_合并\.csv", "<INPUT_DATA_CSV>"),
        (r"/mnt/agent-a/deerflow/MyFile/modules/aeromagnetic/Input/补偿-滤波_2\.1-2\.8_合并\.csv", "<INPUT_DATA_CSV>"),
        (r"补偿-滤波_2\.1-2\.8_合并\.csv", "<INPUT_DATA_CSV>"),
        (r"/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic/Output/skillx_[^\s\"'，,)\]]+", "<PROJECT_OUTPUT_RUN>"),
        (r"/mnt/agent-a/deerflow/MyFile/modules/aeromagnetic/Output/skillx_[^\s\"'，,)\]]+", "<SANDBOX_OUTPUT_RUN>"),
        (r"MyFile/modules/aeromagnetic/Output/skillx_[^\s\"'，,)\]]+", "MyFile/modules/aeromagnetic/Output/<RUN_DIR>"),
        (r"Output/skillx_[^\s\"'，,)\]]+", "Output/<RUN_DIR>"),
        (r"/home/djk/桌面/AgentA/deerflow", "<PROJECT_ROOT>"),
        (r"/mnt/agent-a/deerflow", "<SANDBOX_PROJECT_ROOT>"),
        (r"/mnt/skills/[^\s\"'，,)\]]+", "<SKILL_DOC_PATH>"),
    ]
    for pattern, replacement in replacements:
        normalized = re.sub(pattern, replacement, normalized)
    return normalized


def normalize_value(value: Any) -> Any:
    if isinstance(value, str):
        return generalize_text(value)
    if isinstance(value, list):
        return [normalize_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): normalize_value(item) for key, item in value.items()}
    return value


def compact_task(task: str) -> str:
    return generalize_text(re.sub(r"\s+", " ", task).strip())


def parse_columns_from_bash_output(text: str) -> list[str]:
    first_line = text.splitlines()[0].strip() if text.splitlines() else ""
    try:
        parsed = ast.literal_eval(first_line)
    except Exception:
        return []
    if not isinstance(parsed, list):
        return []
    columns = [str(item).strip() for item in parsed]
    relevant = [col for col in columns if col in RELEVANT_COLUMNS]
    return relevant or columns[:12]


def parse_write_file_job(args: dict[str, Any]) -> dict[str, Any]:
    job = json_content(args.get("content")) or {}
    return {
        "description": generalize_text(str(args.get("description") or "")),
        "path": normalize_value(args.get("path")),
        "append": bool(args.get("append", False)),
        "job": normalize_value(job),
    }


def project_tool_arguments(name: str, args: dict[str, Any]) -> dict[str, Any] | None:
    if name == "bash":
        command = str(args.get("command") or "")
        description = str(args.get("description") or "")
        if "read_csv" not in command and "mkdir" not in command:
            return None
        return {
            "purpose": "prepare_output_and_inspect_input_csv",
            "description": generalize_text(description),
            "command_summary": "create output directory, read first rows, print CSV columns",
            "input_csv": "<INPUT_DATA_CSV>" if "补偿-滤波_2.1-2.8_合并.csv" in command else None,
        }
    if name == "write_file":
        job = parse_write_file_job(args)
        if not job["job"]:
            return None
        return job
    if name in AEROMAGNETIC_TOOL_NAMES:
        keep = {
            key: args.get(key)
            for key in ("job_path", "compact", "debug")
            if key in args
        }
        return normalize_value(keep)
    return None


def project_tool_response(name: str, text: str, max_tool_chars: int) -> dict[str, Any] | str | None:
    if name == "write_file":
        return {"status": "success" if text.strip() == "OK" else "unknown"}
    if name == "bash":
        columns = parse_columns_from_bash_output(text)
        return {
            "status": "success" if text and not text.startswith("Error:") else "error",
            "observed_columns": columns,
            "sample_rows_checked": 3 if columns else None,
        }
    if name in AEROMAGNETIC_TOOL_NAMES:
        payload = json_content(text)
        if not payload:
            return truncate_text(generalize_text(text), max_tool_chars)
        keep_keys = (
            "status",
            "returncode",
            "task",
            "mode",
            "method",
            "row_count",
            "level_count",
            "dpi",
            "grid_rows",
            "job",
            "inputs",
            "outputs",
            "error_code",
            "error",
        )
        return normalize_value({key: payload.get(key) for key in keep_keys if key in payload})
    return None


def dumps_compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def make_tool_step(name: str, content: Any, tool_call_id: str) -> dict[str, Any]:
    return {
        "role": "tool",
        "name": name,
        "id": tool_call_id,
        "content": dumps_compact(content),
    }


def classify_window(name: str, args: dict[str, Any] | None, response: Any | None = None) -> str:
    if name == "bash":
        return "inspection"
    haystack = dumps_compact({"name": name, "args": args or {}, "response": response or {}}).lower()
    if "plot" in haystack or "contour" in haystack or "png" in haystack:
        return "plotting"
    if "filter" in haystack or "gaussian" in haystack or "smoothing" in haystack:
        return "filtering"
    if "interpolate" in haystack or "idw" in haystack or "grid" in haystack:
        return "interpolation"
    if name == "bash":
        return "inspection"
    return "other"


def append_window(
    windows: dict[str, list[dict[str, Any]]],
    label: str,
    task_step: dict[str, Any],
    tool_step: dict[str, Any] | None = None,
) -> None:
    if label not in windows:
        windows[label] = []
    windows[label].append(task_step)
    if tool_step is not None:
        windows[label].append(tool_step)


def compact_history(task: str, messages: list[dict[str, Any]], *, max_tool_chars: int) -> PreprocessResult:
    history: list[dict[str, Any]] = []
    if task:
        history.append({"role": "user", "content": compact_task(task)})

    for message in messages:
        role = role_of(message)
        if role == "assistant":
            tool_calls = []
            for raw_call in message.get("tool_calls") or []:
                call = normalize_tool_call(raw_call)
                if call and call["name"] in CORE_TOOL_NAMES:
                    call["arguments"] = normalize_value(call["arguments"])
                    tool_calls.append(call)
            if tool_calls:
                history.append({"role": "assistant", "content": "", "tool_calls": tool_calls})
            continue
        if role != "tool":
            continue
        name = str(message.get("name") or "")
        if name not in CORE_TOOL_NAMES:
            continue
        text = generalize_text(content_text(message))
        if name == "write_file" and text.strip() != "OK":
            continue
        step: dict[str, Any] = {
            "role": "tool",
            "name": name,
            "content": truncate_text(text, max_tool_chars),
        }
        if message.get("tool_call_id"):
            step["id"] = str(message["tool_call_id"])
        history.append(step)

    return PreprocessResult(
        task_history=history,
        metadata={
            "preprocess_mode": "compact",
            "max_tool_chars": max_tool_chars,
            "kept_messages": len(history),
        },
    )


def projected_history(task: str, messages: list[dict[str, Any]], *, max_tool_chars: int) -> PreprocessResult:
    history: list[dict[str, Any]] = [{"role": "user", "content": compact_task(task)}] if task else []
    windows: dict[str, list[dict[str, Any]]] = {}
    pending_calls: list[dict[str, Any]] = []
    sequence = 0

    for message in messages:
        role = role_of(message)
        if role == "assistant":
            pending_calls = []
            for raw_call in message.get("tool_calls") or []:
                call = normalize_tool_call(raw_call)
                if not call or call["name"] not in CORE_TOOL_NAMES:
                    continue
                projected_args = project_tool_arguments(call["name"], call["arguments"])
                if projected_args is None:
                    continue
                sequence += 1
                call_id = call["id"] or f"projected_{sequence}_{call['name']}"
                projected_call = {
                    "id": call_id,
                    "name": call["name"],
                    "arguments": projected_args,
                    "requestor": "assistant",
                }
                assistant_step = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [projected_call],
                }
                history.append(assistant_step)
                pending_calls.append(projected_call)
            continue

        if role != "tool":
            continue
        name = str(message.get("name") or "")
        if name not in CORE_TOOL_NAMES:
            continue
        matched = None
        tool_call_id = str(message.get("tool_call_id") or "")
        for call in pending_calls:
            if call["name"] == name and (not tool_call_id or call["id"] == tool_call_id):
                matched = call
                break
        if matched is None:
            continue
        projected_response = project_tool_response(name, content_text(message), max_tool_chars)
        if projected_response is None:
            continue
        tool_step = make_tool_step(name, projected_response, matched["id"])
        history.append(tool_step)

        label = classify_window(name, matched.get("arguments"), projected_response)
        assistant_step = {"role": "assistant", "content": "", "tool_calls": [matched]}
        append_window(windows, label, assistant_step, tool_step)

    base_user = [{"role": "user", "content": compact_task(task)}] if task else []
    for label, steps in list(windows.items()):
        windows[label] = base_user + steps

    return PreprocessResult(
        task_history=history,
        metadata={
            "preprocess_mode": "projected",
            "max_tool_chars": max_tool_chars,
            "kept_messages": len(history),
            "step_windows": windows,
        },
    )


def preprocess_task_history(
    *,
    task: str,
    messages: list[dict[str, Any]],
    mode: str,
    max_tool_chars: int = 900,
) -> PreprocessResult | None:
    if mode == "raw":
        return None
    if mode == "compact":
        return compact_history(task, messages, max_tool_chars=max_tool_chars)
    if mode == "projected":
        return projected_history(task, messages, max_tool_chars=max_tool_chars)
    raise ValueError(f"Unknown SkillX preprocess mode: {mode}")
