#!/usr/bin/env python3
"""Run repeated DeerFlow SkillX evaluations and export dialogues."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from run_skillx_ab_test import (
    ensure_auth_env,
    read_skillx_enabled,
    read_skillx_library_path,
    repo_root_from_script,
    run_case,
    set_skillx_enabled,
    set_skillx_library_path,
)


def backend_src(root: Path) -> Path:
    return root / "backend" / "packages" / "harness"


def export_thread_dialogue(root: Path, thread_id: str) -> list[str]:
    sys.path.insert(0, str(backend_src(root)))
    from export_deerflow_dialogues import export_dialogues

    paths = export_dialogues(
        root / "backend/.deer-flow/data/deerflow.db",
        root / "MyFile/docs/对话",
        thread_id,
    )
    return [str(path) for path in paths]


def aggregate_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    by_label: dict[str, list[dict[str, Any]]] = {}
    for result in results:
        by_label.setdefault(str(result["label"]), []).append(result)

    aggregate: dict[str, Any] = {}
    for label, items in by_label.items():
        count = len(items)
        successes = sum(1 for item in items if item.get("success"))
        aggregate[label] = {
            "runs": count,
            "successes": successes,
            "success_rate": successes / count if count else 0.0,
            "avg_total_tokens": round(sum((item.get("usage") or {}).get("total_tokens", 0) for item in items) / count, 2) if count else 0,
            "avg_input_tokens": round(sum((item.get("usage") or {}).get("input_tokens", 0) for item in items) / count, 2) if count else 0,
            "avg_output_tokens": round(sum((item.get("usage") or {}).get("output_tokens", 0) for item in items) / count, 2) if count else 0,
            "avg_tool_calls": round(sum(item.get("tool_call_count", 0) for item in items) / count, 2) if count else 0,
            "avg_tool_results": round(sum(item.get("tool_result_count", 0) for item in items) / count, 2) if count else 0,
            "failed_tool_results": sum(item.get("failed_tool_results", 0) for item in items),
            "threads": [item.get("thread_id") for item in items],
        }
    return aggregate


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    parser = argparse.ArgumentParser(description="Run repeated SkillX DeerFlow evaluations.")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--cases", choices=("both", "off", "on"), default="both")
    parser.add_argument("--output-prefix", default=f"skillx_multi_eval_{stamp}")
    parser.add_argument("--model", default=None)
    parser.add_argument("--recursion-limit", type=int, default=80)
    parser.add_argument("--config", type=Path, default=root / "config.yaml")
    parser.add_argument("--input-csv", type=Path, default=root / "backend/.deer-flow/users/69a89b37-1ea2-4057-8aba-8c132e985837/threads/68417857-40c0-4abb-8aa8-43cf3b7e75f1/user-data/uploads/MagDC_提取_X_Y_MagDC.csv")
    parser.add_argument("--x-column", default="X")
    parser.add_argument("--y-column", default="Y")
    parser.add_argument("--value-column", default="MagDC")
    parser.add_argument("--output-stem", default=None, help="Output filename prefix. Defaults to a sanitized value-column.")
    parser.add_argument("--summary-out", type=Path, default=None)
    parser.add_argument("--library-path", type=Path, default=None, help="Temporarily use this SkillX library for enabled cases.")
    parser.add_argument("--export-dialogues", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = repo_root_from_script()
    sys.path.insert(0, str(backend_src(root)))
    ensure_auth_env()
    args = parse_args(argv)
    if args.trials < 1:
        raise SystemExit("--trials must be >= 1")

    from langgraph.checkpoint.sqlite import SqliteSaver

    original_enabled = read_skillx_enabled(args.config)
    original_library = read_skillx_library_path(args.config)
    results: list[dict[str, Any]] = []
    exported: dict[str, list[str]] = {}
    try:
        with SqliteSaver.from_conn_string(str(root / "backend/.deer-flow/data/deerflow.db")) as checkpointer:
            checkpointer.setup()
            for trial in range(1, args.trials + 1):
                trial_prefix = f"{args.output_prefix}/trial_{trial:02d}"
                run_args = SimpleNamespace(
                    config=args.config,
                    input_csv=args.input_csv,
                    x_column=args.x_column,
                    y_column=args.y_column,
                    value_column=args.value_column,
                    output_stem=args.output_stem,
                    output_prefix=trial_prefix,
                    model=args.model,
                    recursion_limit=args.recursion_limit,
                    library_path=args.library_path,
                )
                if args.cases in {"both", "off"}:
                    result = run_case("off", False, args=run_args, root=root, checkpointer=checkpointer)
                    result["trial"] = trial
                    results.append(result)
                    if args.export_dialogues:
                        exported[result["thread_id"]] = export_thread_dialogue(root, result["thread_id"])
                if args.cases in {"both", "on"}:
                    result = run_case("on", True, args=run_args, root=root, checkpointer=checkpointer)
                    result["trial"] = trial
                    results.append(result)
                    if args.export_dialogues:
                        exported[result["thread_id"]] = export_thread_dialogue(root, result["thread_id"])
    finally:
        set_skillx_enabled(args.config, original_enabled)
        set_skillx_library_path(args.config, original_library)

    summary = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "output_prefix": args.output_prefix,
        "trials": args.trials,
        "cases": args.cases,
        "aggregate": aggregate_results(results),
        "exported_dialogues": exported,
        "results": results,
    }
    summary_out = args.summary_out or (root / "MyFile/docs/对话" / f"{args.output_prefix.replace('/', '_')}-multi-summary.json")
    summary_out.parent.mkdir(parents=True, exist_ok=True)
    summary_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {summary_out}")
    print(json.dumps(summary["aggregate"], ensure_ascii=False, indent=2))
    return 0 if all(item.get("success") for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
