#!/usr/bin/env python3
"""Run a live DeerFlow SkillX on/off comparison and export dialogues."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any


def repo_root_from_script() -> Path:
    return Path(__file__).resolve().parents[2]


def backend_src(root: Path) -> Path:
    return root / "backend" / "packages" / "harness"


def read_skillx_enabled(config_path: Path) -> bool:
    text = config_path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        raise RuntimeError(f"Missing skillx block in {config_path}")
    enabled = re.search(r"(?m)^[ \t]+enabled:[ \t]*(true|false)[ \t]*$", match.group("body"))
    if not enabled:
        raise RuntimeError(f"Missing skillx.enabled in {config_path}")
    return enabled.group(1) == "true"


def read_skillx_library_path(config_path: Path) -> str:
    text = config_path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        raise RuntimeError(f"Missing skillx block in {config_path}")
    path_match = re.search(r"(?m)^[ \t]+library_path:\s*(.+?)\s*$", match.group("body"))
    if not path_match:
        raise RuntimeError(f"Missing skillx.library_path in {config_path}")
    return path_match.group(1).strip().strip("\"'")


def set_skillx_enabled(config_path: Path, enabled: bool) -> None:
    text = config_path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        raise RuntimeError(f"Missing skillx block in {config_path}")
    enabled_match = re.search(r"(?m)^[ \t]+enabled:[ \t]*(true|false)[ \t]*$", match.group("body"))
    replacement = f"  enabled: {'true' if enabled else 'false'}"
    if enabled_match:
        start = match.start("body") + enabled_match.start()
        end = match.start("body") + enabled_match.end()
        text = text[:start] + replacement + text[end:]
    else:
        text = text[: match.start("body")] + replacement + "\n" + text[match.start("body") :]
    config_path.write_text(text, encoding="utf-8")


def set_skillx_library_path(config_path: Path, library_path: str | Path) -> None:
    text = config_path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        raise RuntimeError(f"Missing skillx block in {config_path}")
    path_match = re.search(r"(?m)^[ \t]+library_path:\s*(.+?)\s*$", match.group("body"))
    replacement = f"  library_path: {library_path}"
    if path_match:
        start = match.start("body") + path_match.start()
        end = match.start("body") + path_match.end()
        text = text[:start] + replacement + text[end:]
    else:
        text = text[: match.start("body")] + replacement + "\n" + text[match.start("body") :]
    config_path.write_text(text, encoding="utf-8")


def ensure_auth_env() -> None:
    os.environ.setdefault("NO_PROXY", "www.boomfirst.cc,boomfirst.cc,localhost,127.0.0.1")
    os.environ.setdefault("no_proxy", os.environ["NO_PROXY"])
    if os.environ.get("OPENAI_API_KEY"):
        return
    auth_path = Path.home() / ".codex" / "auth.json"
    if not auth_path.is_file():
        return
    try:
        payload = json.loads(auth_path.read_text(encoding="utf-8"))
    except Exception:
        return
    for key in ("OPENAI_API_KEY", "api_key"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            os.environ["OPENAI_API_KEY"] = value.strip()
            return


def output_stem_from_value(value_column: str, explicit: str | None = None) -> str:
    if explicit:
        return explicit
    stem = re.sub(r"[^0-9A-Za-z_]+", "_", value_column.strip()).strip("_").lower()
    return stem or "mag"


def make_prompt(input_csv: Path, output_dir: str, *, x_column: str, y_column: str, value_column: str, output_stem: str) -> str:
    grid_name = f"{output_stem}_grid_idw.csv"
    smooth_name = f"{output_stem}_grid_idw_gaussian_sigma1.csv"
    png_name = f"{output_stem}_contour_idw_gaussian_15lvl_300dpi.png"
    return (
        "按我上次绘制等值线图的对话轨迹，真实跑一次完整流程。"
        f"输入 CSV 是 {input_csv}，坐标列名是 {x_column}、{y_column}，数值列名是 {value_column}。"
        f"请输出到 MyFile/modules/aeromagnetic/Output/{output_dir}。"
        "要求用 IDW 插值生成规则网格，再做 gaussian_grid 平滑 sigma=1.0，"
        "最后绘制 15 级、300 DPI 的 PNG 等值线图。"
        f"输出文件名必须分别是 {grid_name}、{smooth_name}、{png_name}，"
        "job 文件名必须是 interpolate.json、filter.json、plot.json。"
        "必须实际调用 aeromagnetic_interpolate、aeromagnetic_filter、aeromagnetic_plot 三个工具；"
        "完成后只汇报生成的 job、网格和平滑等值线 PNG 路径。"
    )


def event_summary(events: list[Any], output_base: Path, *, output_stem: str) -> dict[str, Any]:
    usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    ai_text_by_id: dict[str, list[str]] = {}
    tool_calls: list[dict[str, Any]] = []
    tool_results: list[dict[str, Any]] = []

    for event in events:
        data = event.data
        if event.type == "end":
            usage = data.get("usage") or usage
            continue
        if event.type != "messages-tuple":
            continue
        if data.get("type") == "ai":
            msg_id = str(data.get("id") or "")
            if data.get("content"):
                ai_text_by_id.setdefault(msg_id, []).append(str(data["content"]))
            for call in data.get("tool_calls") or []:
                tool_calls.append(call)
        elif data.get("type") == "tool":
            content = str(data.get("content") or "")
            status = None
            try:
                payload = json.loads(content)
                status = payload.get("status")
            except Exception:
                status = "error" if content.startswith("Error:") else None
            tool_results.append(
                {
                    "name": data.get("name"),
                    "status": status,
                    "content_preview": content[:600],
                }
            )

    final_text = ""
    if ai_text_by_id:
        last_id = next(reversed(ai_text_by_id))
        final_text = "".join(ai_text_by_id[last_id])

    expected = {
        "grid": output_base / f"{output_stem}_grid_idw.csv",
        "smooth_grid": output_base / f"{output_stem}_grid_idw_gaussian_sigma1.csv",
        "png": output_base / f"{output_stem}_contour_idw_gaussian_15lvl_300dpi.png",
        "interpolate_job": output_base / "interpolate.json",
        "filter_job": output_base / "filter.json",
        "plot_job": output_base / "plot.json",
    }
    successful_key_tools = [
        r
        for r in tool_results
        if r.get("name") in {"aeromagnetic_interpolate", "aeromagnetic_filter", "aeromagnetic_plot"} and r.get("status") == "success"
    ]
    failed_tool_results = [r for r in tool_results if r.get("status") not in (None, "success")]
    return {
        "usage": usage,
        "tool_call_count": sum(len(e.data.get("tool_calls") or []) for e in events if e.type == "messages-tuple" and e.data.get("type") == "ai"),
        "tool_result_count": len(tool_results),
        "successful_key_tool_results": len(successful_key_tools),
        "failed_tool_results": len(failed_tool_results),
        "success": all(path.exists() and path.stat().st_size > 0 for path in expected.values()) and len(successful_key_tools) >= 3,
        "files": {name: path.exists() for name, path in expected.items()},
        "sizes": {name: path.stat().st_size if path.exists() else 0 for name, path in expected.items()},
        "final_text": final_text,
        "tool_results": tool_results,
    }


def run_case(label: str, enabled: bool, *, args: argparse.Namespace, root: Path, checkpointer: Any) -> dict[str, Any]:
    from deerflow.client import DeerFlowClient
    from deerflow.config.app_config import reload_app_config
    from deerflow.runtime.checkpointer import reset_checkpointer

    set_skillx_enabled(args.config, enabled)
    if getattr(args, "library_path", None):
        set_skillx_library_path(args.config, str(args.library_path))
    reload_app_config(str(args.config))
    reset_checkpointer()

    thread_id = f"skillx-ab-{label}-{uuid.uuid4().hex[:8]}"
    output_rel = f"{args.output_prefix}/{label}"
    output_base = root / "MyFile/modules/aeromagnetic/Output" / output_rel
    output_base.mkdir(parents=True, exist_ok=True)

    client = DeerFlowClient(
        config_path=str(args.config),
        checkpointer=checkpointer,
        model_name=args.model,
        thinking_enabled=False,
        subagent_enabled=False,
    )

    output_stem = output_stem_from_value(args.value_column, args.output_stem)
    prompt = make_prompt(
        args.input_csv,
        output_rel,
        x_column=args.x_column,
        y_column=args.y_column,
        value_column=args.value_column,
        output_stem=output_stem,
    )
    started = time.monotonic()
    events: list[Any] = []
    error = None
    try:
        for event in client.stream(prompt, thread_id=thread_id, recursion_limit=args.recursion_limit):
            events.append(event)
    except Exception as exc:
        error = repr(exc)
    elapsed = round(time.monotonic() - started, 2)

    summary = event_summary(events, output_base, output_stem=output_stem)
    summary.update(
        {
            "label": label,
            "skillx_enabled": enabled,
            "thread_id": thread_id,
            "elapsed_sec": elapsed,
            "output_dir": str(output_base),
            "x_column": args.x_column,
            "y_column": args.y_column,
            "value_column": args.value_column,
            "output_stem": output_stem,
            "error": error,
        }
    )
    if error:
        summary["success"] = False
    return summary


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    parser = argparse.ArgumentParser(description="Run live SkillX on/off DeerFlow comparison.")
    parser.add_argument("--config", type=Path, default=root / "config.yaml")
    parser.add_argument("--db", type=Path, default=root / "backend/.deer-flow/data/deerflow.db")
    parser.add_argument("--input-csv", type=Path, default=root / "backend/.deer-flow/users/69a89b37-1ea2-4057-8aba-8c132e985837/threads/68417857-40c0-4abb-8aa8-43cf3b7e75f1/user-data/uploads/MagDC_提取_X_Y_MagDC.csv")
    parser.add_argument("--x-column", default="X")
    parser.add_argument("--y-column", default="Y")
    parser.add_argument("--value-column", default="MagDC")
    parser.add_argument("--output-stem", default=None, help="Output filename prefix. Defaults to a sanitized value-column.")
    parser.add_argument("--output-prefix", default=f"skillx_ab_{stamp}")
    parser.add_argument("--model", default=None)
    parser.add_argument("--recursion-limit", type=int, default=80)
    parser.add_argument("--summary-out", type=Path, default=None)
    parser.add_argument("--cases", choices=("both", "off", "on"), default="both", help="Which SkillX cases to run.")
    parser.add_argument("--library-path", type=Path, default=None, help="Temporarily use this SkillX library for enabled cases.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = repo_root_from_script()
    sys.path.insert(0, str(backend_src(root)))
    ensure_auth_env()
    args = parse_args(argv)
    original_enabled = read_skillx_enabled(args.config)
    original_library = read_skillx_library_path(args.config)
    summary_out = args.summary_out or (root / "MyFile/docs/对话" / f"{args.output_prefix}-summary.json")

    from langgraph.checkpoint.sqlite import SqliteSaver

    results = []
    try:
        with SqliteSaver.from_conn_string(str(args.db)) as checkpointer:
            checkpointer.setup()
            if args.cases in {"both", "off"}:
                results.append(run_case("off", False, args=args, root=root, checkpointer=checkpointer))
            if args.cases in {"both", "on"}:
                results.append(run_case("on", True, args=args, root=root, checkpointer=checkpointer))
    finally:
        set_skillx_enabled(args.config, original_enabled)
        set_skillx_library_path(args.config, original_library)

    aggregate = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "input_csv": str(args.input_csv),
        "output_prefix": args.output_prefix,
        "success_rate_by_run": {item["label"]: 1.0 if item["success"] else 0.0 for item in results},
        "results": results,
    }
    summary_out.parent.mkdir(parents=True, exist_ok=True)
    summary_out.write_text(json.dumps(aggregate, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {summary_out}")
    for item in results:
        print(
            f"{item['label']}: success={item['success']} usage={item['usage']} "
            f"tool_calls={item['tool_call_count']} tool_results={item['tool_result_count']} thread_id={item['thread_id']}"
        )
    return 0 if all(item["success"] for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
