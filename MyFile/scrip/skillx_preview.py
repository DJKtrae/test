#!/usr/bin/env python3
"""Preview the SkillX system-prompt section for a user query.

Usage:
    python MyFile/scrip/skillx_preview.py "用 X Y MagDC 画平滑等值线图"
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace


def repo_root_from_script() -> Path:
    return Path(__file__).resolve().parents[2]


def backend_src(root: Path) -> Path:
    return root / "backend" / "packages" / "harness"


def load_app_config(config_path: Path) -> SimpleNamespace:
    text = config_path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        return SimpleNamespace(skillx=None)
    skillx: dict[str, object] = {}
    for raw_line in match.group("body").splitlines():
        line = raw_line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip().strip("\"'")
        if value.lower() in {"true", "false"}:
            parsed: object = value.lower() == "true"
        else:
            try:
                parsed = int(value)
            except ValueError:
                try:
                    parsed = float(value)
                except ValueError:
                    parsed = value
        skillx[key.strip()] = parsed
    return SimpleNamespace(skillx=skillx)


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


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    parser = argparse.ArgumentParser(description="Preview SkillX text injected into the DeerFlow system prompt.")
    parser.add_argument("query", nargs="?", default="用 X Y MagDC 数据按上次那种平滑等值线图做法重新画一张")
    parser.add_argument("--config", type=Path, default=root / "config.yaml")
    parser.add_argument("--library-path", type=Path, help="Preview this SkillX library without editing config.yaml.")
    parser.add_argument("--model", help="Model name for native SkillX pseudo-plan/filter preview.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = repo_root_from_script()
    sys.path.insert(0, str(backend_src(root)))

    from deerflow.config.app_config import reload_app_config
    from deerflow.models import create_chat_model
    from deerflow.skillx.library import aload_matching_prompt_section, load_matching_prompt_section

    args = parse_args(argv)
    if not args.config.is_file():
        print(f"Config file not found: {args.config}", file=sys.stderr)
        return 2

    app_config = load_app_config(args.config)
    if args.library_path:
        app_config.skillx = dict(app_config.skillx or {})
        app_config.skillx["enabled"] = True
        app_config.skillx["library_path"] = str(args.library_path)
    if (app_config.skillx or {}).get("native_inference"):
        ensure_auth_env()
        resolved_config = reload_app_config(str(args.config))
        model = create_chat_model(name=args.model, thinking_enabled=False, app_config=resolved_config, attach_tracing=False)
        section = asyncio.run(aload_matching_prompt_section(args.query, app_config, model=model))
    else:
        section = load_matching_prompt_section(args.query, app_config)
    if not section:
        print("SkillX preview is empty. Check skillx.enabled, library_path, and min_score.")
        return 1

    print(section)
    print(f"\n---\nchars={len(section)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
