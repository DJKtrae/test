#!/usr/bin/env python3
"""Create a SkillX candidate library from DeerFlow dialogues and evaluate it."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from skillx_library_manage import apply_candidate
from skillx_manual_update_oneclick import repo_root_from_script


def resolve_repo_path(root: Path, path: Path | None) -> Path | None:
    if path is None or path.is_absolute():
        return path
    return root / path


def run_command(command: list[str], *, cwd: Path, allow_failure: bool = False) -> int:
    print("+ " + " ".join(command), flush=True)
    completed = subprocess.run(command, cwd=cwd, check=False)
    if completed.returncode and not allow_failure:
        raise RuntimeError(f"Command failed with exit code {completed.returncode}: {' '.join(command)}")
    return completed.returncode


def aggregate_for(summary_path: Path, label: str) -> dict[str, Any]:
    if not summary_path.is_file():
        return {}
    payload = json.loads(summary_path.read_text(encoding="utf-8"))
    aggregate = payload.get("aggregate")
    if isinstance(aggregate, dict):
        value = aggregate.get(label)
        return value if isinstance(value, dict) else {}
    return {}


def recommendation(summary_path: Path, cases: str) -> dict[str, Any]:
    on = aggregate_for(summary_path, "on")
    off = aggregate_for(summary_path, "off")
    if cases == "both" and on and off:
        on_success = float(on.get("success_rate") or 0)
        off_success = float(off.get("success_rate") or 0)
        on_tokens = float(on.get("avg_total_tokens") or 0)
        off_tokens = float(off.get("avg_total_tokens") or 0)
        better = on_success > off_success or (on_success == off_success and on_tokens > 0 and off_tokens > 0 and on_tokens <= off_tokens)
        return {
            "decision": "apply_candidate" if better and on_success >= off_success else "review_before_apply",
            "reason": "candidate on-case is not worse on success rate and is no more expensive in tokens"
            if better and on_success >= off_success
            else "candidate did not clearly beat the off baseline",
            "on": on,
            "off": off,
        }
    if on:
        on_success = float(on.get("success_rate") or 0)
        return {
            "decision": "review_before_apply" if on_success < 1 else "candidate_smoke_passed",
            "reason": "on-only evaluation cannot prove improvement over baseline",
            "on": on,
        }
    return {"decision": "no_recommendation", "reason": "missing evaluation aggregate"}


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    parser = argparse.ArgumentParser(description="Run SkillX candidate learning and evaluate the candidate library in DeerFlow.")
    parser.add_argument("--thread-id", action="append", help="Export this DeerFlow thread before learning. Can be repeated.")
    parser.add_argument("--dialogue", action="append", type=Path, help="Existing DeerFlow dialogue JSON. Can be repeated.")
    parser.add_argument("--summary", type=Path, help="Summary JSON used to derive trajectory rewards.")
    parser.add_argument("--out-dir", type=Path, default=root / "MyFile/SkillX-main/skillx_db/aeromagnetic-contour/learn-and-eval" / stamp)
    parser.add_argument("--model", default="gpt-5.5")
    parser.add_argument("--filter-timing", default="none", choices=("pre_merge", "post_merge", "both", "none"))
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--cases", choices=("both", "on"), default="both")
    parser.add_argument("--recursion-limit", type=int, default=100)
    parser.add_argument("--apply-if-better", action="store_true", help="Apply the candidate only when the summary recommendation says apply_candidate.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = repo_root_from_script()
    args = parse_args(argv)
    args.out_dir = resolve_repo_path(root, args.out_dir) or args.out_dir
    args.summary = resolve_repo_path(root, args.summary)
    dialogues = [resolve_repo_path(root, path) for path in (args.dialogue or [])]
    output_prefix = f"skillx_learn_eval_{args.out_dir.name}"
    eval_summary = root / "MyFile/docs/对话" / f"{output_prefix}-multi-summary.json"

    update_cmd = [
        "bash",
        str(root / "MyFile/scrip/skillx_manual_update_oneclick.sh"),
        "--out-dir",
        str(args.out_dir),
        "--model",
        args.model,
        "--filter-timing",
        args.filter_timing,
    ]
    for thread_id in args.thread_id or []:
        update_cmd.extend(["--thread-id", thread_id])
    for dialogue in dialogues:
        update_cmd.extend(["--dialogue", str(dialogue)])
    if args.summary:
        update_cmd.extend(["--summary", str(args.summary)])
    run_command(update_cmd, cwd=root)

    candidate = args.out_dir / "extraction_skill_library.json"
    if not candidate.is_file():
        raise RuntimeError(f"Candidate library missing after update: {candidate}")

    eval_cmd = [
        "bash",
        str(root / "MyFile/scrip/skillx_multi_case_eval.sh"),
        "--trials",
        str(args.trials),
        "--cases",
        args.cases,
        "--output-prefix",
        output_prefix,
        "--model",
        args.model,
        "--recursion-limit",
        str(args.recursion_limit),
        "--library-path",
        str(candidate),
        "--summary-out",
        str(eval_summary),
    ]
    eval_exit = run_command(eval_cmd, cwd=root, allow_failure=True)
    advice = recommendation(eval_summary, args.cases)
    applied = None
    if args.apply_if_better and advice.get("decision") == "apply_candidate":
        applied = apply_candidate(root, candidate)

    result = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "candidate": str(candidate),
        "candidate_update_dir": str(args.out_dir),
        "eval_summary": str(eval_summary),
        "eval_exit_code": eval_exit,
        "recommendation": advice,
        "applied": applied,
    }
    result_path = args.out_dir / "learn_and_eval_summary.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if eval_exit in (0, 1) else eval_exit


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
