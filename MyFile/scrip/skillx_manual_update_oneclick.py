#!/usr/bin/env python3
"""One-click manual SkillX update from a DeerFlow dialogue trajectory.

This is the manual, auditable path:
1. Export/accept a DeerFlow dialogue JSON.
2. Convert it to SkillX trajectory JSONL.
3. Run SkillX extraction pipeline into a candidate output directory.
4. Optionally apply the candidate library to DeerFlow config's SkillX library path.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from deerflow_dialogue_to_skillx_trajectory import dialogue_to_trajectory, reward_from_summary


def repo_root_from_script() -> Path:
    return Path(__file__).resolve().parents[2]


def load_auth_env(root: Path) -> None:
    os.environ.setdefault("NO_PROXY", "www.boomfirst.cc,boomfirst.cc,localhost,127.0.0.1")
    os.environ.setdefault("no_proxy", os.environ["NO_PROXY"])
    config = root / "config.yaml"
    if config.is_file() and not os.environ.get("OPENAI_BASE_URL"):
        text = config.read_text(encoding="utf-8")
        match = re.search(r"(?m)^\s*base_url:\s*(\S+)\s*$", text)
        if match:
            os.environ["OPENAI_BASE_URL"] = match.group(1)
    if os.environ.get("OPENAI_API_KEY"):
        return
    auth = Path.home() / ".codex" / "auth.json"
    if not auth.is_file():
        return
    try:
        payload = json.loads(auth.read_text(encoding="utf-8"))
    except Exception:
        return
    for key in ("OPENAI_API_KEY", "api_key"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            os.environ["OPENAI_API_KEY"] = value.strip()
            return


def latest_matching_file(directory: Path, pattern: str) -> Path | None:
    files = sorted(directory.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def resolve_repo_path(path: Path | None, root: Path) -> Path | None:
    if path is None or path.is_absolute():
        return path
    root_path = root / path
    if root_path.exists() or root_path.parent.exists():
        return root_path
    if path.exists():
        return path
    return path


def export_dialogue(root: Path, thread_id: str, out_dir: Path) -> Path:
    backend_src = root / "backend" / "packages" / "harness"
    sys.path.insert(0, str(backend_src))
    script_dir = root / "MyFile" / "scrip"
    sys.path.insert(0, str(script_dir))
    from export_deerflow_dialogues import export_dialogues

    db = root / "backend" / ".deer-flow" / "data" / "deerflow.db"
    before = set(out_dir.glob("*.json"))
    changed = export_dialogues(db, out_dir, thread_id)
    if changed:
        return changed[0]
    after = sorted((set(out_dir.glob("*.json")) - before) or set(out_dir.glob(f"*{thread_id[:16]}*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
    if after:
        return after[0]
    raise RuntimeError(f"No dialogue export found for thread_id={thread_id}")


def write_trajectory(
    dialogues: list[Path],
    summary: Path | None,
    out_path: Path,
    *,
    preprocess_mode: str,
    max_tool_chars: int,
) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for path in dialogues:
        dialogue = json.loads(path.read_text(encoding="utf-8"))
        thread_id = str(dialogue.get("thread_id") or "")
        trajectory = dialogue_to_trajectory(
            dialogue,
            reward=reward_from_summary(summary, thread_id),
            preprocess_mode=preprocess_mode,
            max_tool_chars=max_tool_chars,
        )
        lines.append(json.dumps(trajectory, ensure_ascii=False))
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


def load_skillx_package(skillx_root: Path) -> Any:
    package_name = "skillx_local"
    spec = importlib.util.spec_from_file_location(
        package_name,
        skillx_root / "__init__.py",
        submodule_search_locations=[str(skillx_root)],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load SkillX package from {skillx_root}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[package_name] = module
    spec.loader.exec_module(module)
    return module


async def run_skillx_pipeline(
    *,
    skillx_root: Path,
    trajectory_path: Path,
    output_dir: Path,
    model: str,
    benchmark: str,
    skill_type: str,
    filter_timing: str,
) -> dict[str, Any]:
    load_skillx_package(skillx_root)
    from skillx_local.pipeline import run_pipeline

    return await run_pipeline(
        trajectories_path=str(trajectory_path),
        output_dir=str(output_dir),
        model=model,
        benchmark=benchmark,
        skill_type=skill_type,
        num_epochs=1,
        batch_size=1,
        max_concurrent=1,
        filter_timing=filter_timing,
        enable_clustering=False,
    )


def current_library_path(root: Path) -> Path:
    text = (root / "config.yaml").read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        raise RuntimeError("Missing skillx block in config.yaml")
    path_match = re.search(r"(?m)^[ \t]+library_path:\s*(.+?)\s*$", match.group("body"))
    if not path_match:
        raise RuntimeError("Missing skillx.library_path in config.yaml")
    raw = path_match.group(1).strip().strip("\"'")
    path = Path(raw)
    return path if path.is_absolute() else root / path


def apply_candidate(candidate: Path, target: Path) -> None:
    if not candidate.is_file():
        raise RuntimeError(f"Candidate library not found: {candidate}")
    if not target.parent.is_dir():
        raise RuntimeError(f"Target directory missing: {target.parent}")
    shutil.copy2(candidate, target)


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    parser = argparse.ArgumentParser(description="Manual one-click SkillX update from DeerFlow dialogue.")
    parser.add_argument("--thread-id", help="Export this DeerFlow thread first.")
    parser.add_argument("--dialogue", action="append", type=Path, help="Existing DeerFlow dialogue JSON. Can be repeated.")
    parser.add_argument("--summary", type=Path, help="Optional A/B summary JSON to derive reward.")
    parser.add_argument("--out-dir", type=Path, default=root / "MyFile/SkillX-main/skillx_db/aeromagnetic-contour/manual-updates" / stamp)
    parser.add_argument("--model", default="gpt-5.5")
    parser.add_argument("--benchmark", default="appworld", choices=("appworld", "bfcl", "tau2bench"))
    parser.add_argument("--skill-type", default="functional", choices=("functional", "atomic", "hybrid"))
    parser.add_argument("--filter-timing", default="none", choices=("pre_merge", "post_merge", "both", "none"))
    parser.add_argument("--preprocess-mode", choices=("raw", "compact", "projected"), default="projected", help="Clean DeerFlow traces before SkillX extraction. projected is the recommended compact action projection.")
    parser.add_argument("--compact-success-trajectory", action="store_true", help="Deprecated alias for --preprocess-mode compact.")
    parser.add_argument("--domain-summary-trajectory", action="store_true", help="Deprecated alias for --preprocess-mode projected.")
    parser.add_argument("--max-tool-chars", type=int, default=900)
    parser.add_argument("--convert-only", action="store_true", help="Only create SkillX trajectory JSONL; do not run extraction.")
    parser.add_argument("--apply", action="store_true", help="Copy candidate extraction_skill_library.json over the configured library path.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = repo_root_from_script()
    args = parse_args(argv)
    if args.domain_summary_trajectory:
        args.preprocess_mode = "projected"
    elif args.compact_success_trajectory and args.preprocess_mode == "raw":
        args.preprocess_mode = "compact"
    args.dialogue = [resolve_repo_path(path, root) for path in (args.dialogue or [])]
    args.summary = resolve_repo_path(args.summary, root)
    args.out_dir = resolve_repo_path(args.out_dir, root) or args.out_dir
    load_auth_env(root)

    dialogues = list(args.dialogue or [])
    if args.thread_id:
        dialogues.append(export_dialogue(root, args.thread_id, root / "MyFile/docs/对话"))
    if not dialogues:
        latest = latest_matching_file(root / "MyFile/docs/对话", "*.json")
        if latest is None:
            raise SystemExit("No dialogue JSON found. Pass --thread-id or --dialogue.")
        dialogues.append(latest)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    trajectory_path = args.out_dir / "deerflow_trajectories.jsonl"
    count = write_trajectory(
        dialogues,
        args.summary,
        trajectory_path,
        preprocess_mode=args.preprocess_mode,
        max_tool_chars=args.max_tool_chars,
    )
    print(f"[1/3] wrote trajectory: {trajectory_path} ({count}, preprocess_mode={args.preprocess_mode})")

    if args.convert_only:
        return 0

    skillx_root = root / "MyFile" / "SkillX-main"
    results = asyncio.run(
        run_skillx_pipeline(
            skillx_root=skillx_root,
            trajectory_path=trajectory_path,
            output_dir=args.out_dir,
            model=args.model,
            benchmark=args.benchmark,
            skill_type=args.skill_type,
            filter_timing=args.filter_timing,
        )
    )
    statistics_path = args.out_dir / "manual_update_result_summary.json"
    statistics_path.write_text(
        json.dumps(
            {
                "statistics": results.get("statistics", {}),
                "final_skills_count": results.get("final_skills_count"),
                "trajectory_path": str(trajectory_path),
                "dialogues": [str(path) for path in dialogues],
                "preprocess_mode": args.preprocess_mode,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[2/3] wrote SkillX candidate output: {args.out_dir}")

    # pipeline.save_results currently writes extraction_skill_library.json.
    candidate = args.out_dir / "extraction_skill_library.json"
    if not candidate.exists():
        raise RuntimeError(f"SkillX pipeline did not produce candidate library: {candidate}")

    if args.apply:
        target = current_library_path(root)
        apply_candidate(candidate, target)
        print(f"[3/3] applied candidate to: {target}")
    else:
        print("[3/3] not applied. Review candidate output first; rerun with --apply to replace configured library.")
    print(f"summary: {statistics_path}")
    print(f"candidate: {candidate}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
