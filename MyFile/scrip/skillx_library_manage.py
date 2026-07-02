#!/usr/bin/env python3
"""Manage the configured DeerFlow SkillX library with backups and rollback."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from skillx_manual_update_oneclick import current_library_path, repo_root_from_script


def backup_dir(root: Path) -> Path:
    return root / "MyFile/SkillX-main/skillx_db/aeromagnetic-contour/backups"


def backup_current(root: Path, *, reason: str) -> Path:
    target = current_library_path(root)
    if not target.is_file():
        raise RuntimeError(f"Configured SkillX library does not exist: {target}")
    out_dir = backup_dir(root)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = out_dir / f"{stamp}-extraction_skill_library.json"
    shutil.copy2(target, backup)
    manifest = backup.with_suffix(".manifest.json")
    manifest.write_text(
        json.dumps(
            {
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "reason": reason,
                "source": str(target),
                "backup": str(backup),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return backup


def latest_backup(root: Path) -> Path | None:
    backups = sorted(backup_dir(root).glob("*-extraction_skill_library.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return backups[0] if backups else None


def apply_candidate(root: Path, candidate: Path) -> dict[str, Any]:
    candidate = candidate.resolve()
    if not candidate.is_file():
        raise RuntimeError(f"Candidate library does not exist: {candidate}")
    target = current_library_path(root)
    before = backup_current(root, reason=f"before applying {candidate}")
    shutil.copy2(candidate, target)
    return {"target": str(target), "candidate": str(candidate), "backup_before_apply": str(before)}


def rollback(root: Path, backup: Path | None) -> dict[str, Any]:
    selected = backup.resolve() if backup else latest_backup(root)
    if selected is None or not selected.is_file():
        raise RuntimeError("No rollback backup found")
    target = current_library_path(root)
    before = backup_current(root, reason=f"before rollback from {selected}")
    shutil.copy2(selected, target)
    return {"target": str(target), "restored_from": str(selected), "backup_before_rollback": str(before)}


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backup, apply, or rollback DeerFlow's configured SkillX library.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Print current configured library and latest backups.")
    sub.add_parser("backup", help="Backup the current configured library.")
    apply_parser = sub.add_parser("apply", help="Backup current library and copy a candidate over it.")
    apply_parser.add_argument("--candidate", type=Path, required=True)
    rollback_parser = sub.add_parser("rollback", help="Restore latest or selected backup.")
    rollback_parser.add_argument("--backup", type=Path)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = repo_root_from_script()
    args = parse_args(argv)
    if args.command == "status":
        target = current_library_path(root)
        backups = sorted(backup_dir(root).glob("*-extraction_skill_library.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:5]
        print(json.dumps({"target": str(target), "target_exists": target.is_file(), "latest_backups": [str(p) for p in backups]}, ensure_ascii=False, indent=2))
        return 0
    if args.command == "backup":
        path = backup_current(root, reason="manual backup")
        print(json.dumps({"backup": str(path)}, ensure_ascii=False, indent=2))
        return 0
    if args.command == "apply":
        print(json.dumps(apply_candidate(root, args.candidate), ensure_ascii=False, indent=2))
        return 0
    if args.command == "rollback":
        print(json.dumps(rollback(root, args.backup), ensure_ascii=False, indent=2))
        return 0
    raise RuntimeError(f"Unsupported command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
