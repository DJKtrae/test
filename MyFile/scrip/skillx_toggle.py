#!/usr/bin/env python3
"""Toggle DeerFlow SkillX retrieval in config.yaml.

Usage:
    python MyFile/scrip/skillx_toggle.py status
    python MyFile/scrip/skillx_toggle.py on
    python MyFile/scrip/skillx_toggle.py off
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def repo_root_from_script() -> Path:
    return Path(__file__).resolve().parents[2]


def set_skillx_enabled(config_path: Path, enabled: bool | None) -> int:
    text = config_path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        if enabled is None:
            print(f"skillx: missing in {config_path}")
            return 1
        block = (
            "\nskillx:\n"
            f"  enabled: {'true' if enabled else 'false'}\n"
            "  library_path: MyFile/SkillX-main/skillx_db/aeromagnetic-contour/deerflow-memory-68417857/extraction_skill_library.json\n"
            "  max_skills: 2\n"
            "  max_chars_per_skill: 500\n"
            "  max_total_chars: 900\n"
            "  min_score: 1\n"
            "  include_score: false\n"
            "  include_type: false\n"
            "  prefer_compact: true\n"
        )
        config_path.write_text(text.rstrip() + block + "\n", encoding="utf-8")
        print(f"skillx.enabled={'true' if enabled else 'false'} ({config_path})")
        return 0

    body = match.group("body")
    enabled_match = re.search(r"(?m)^[ \t]+enabled:[ \t]*(true|false)[ \t]*$", body)
    if enabled is None:
        state = enabled_match.group(1) if enabled_match else "missing"
        print(f"skillx.enabled={state} ({config_path})")
        return 0

    replacement = f"  enabled: {'true' if enabled else 'false'}"
    if enabled_match:
        start = match.start("body") + enabled_match.start()
        end = match.start("body") + enabled_match.end()
        text = text[:start] + replacement + text[end:]
    else:
        insert_at = match.start("body")
        text = text[:insert_at] + replacement + "\n" + text[insert_at:]
    config_path.write_text(text, encoding="utf-8")
    print(f"skillx.enabled={'true' if enabled else 'false'} ({config_path})")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    parser = argparse.ArgumentParser(description="Toggle SkillX in DeerFlow config.yaml.")
    parser.add_argument("action", choices=("on", "off", "status"))
    parser.add_argument("--config", type=Path, default=root / "config.yaml")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    if not args.config.is_file():
        print(f"Config file not found: {args.config}", file=sys.stderr)
        return 2
    if args.action == "status":
        return set_skillx_enabled(args.config, None)
    return set_skillx_enabled(args.config, args.action == "on")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
