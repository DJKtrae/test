"""Helpers for reusing OpenAI API keys from local Codex CLI auth."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def _home_dir() -> Path:
    home = os.getenv("HOME")
    if home:
        return Path(home).expanduser()
    return Path.home()


def _codex_auth_path() -> Path:
    configured_path = os.getenv("CODEX_AUTH_PATH")
    if configured_path:
        return Path(configured_path).expanduser()
    return _home_dir() / ".codex/auth.json"


def _extract_openai_api_key(data: dict[str, Any]) -> str | None:
    candidates = [
        data.get("OPENAI_API_KEY"),
        data.get("openai_api_key"),
        data.get("api_key"),
    ]
    tokens = data.get("tokens")
    if isinstance(tokens, dict):
        candidates.extend(
            [
                tokens.get("OPENAI_API_KEY"),
                tokens.get("openai_api_key"),
                tokens.get("api_key"),
            ]
        )

    for value in candidates:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def load_openai_api_key_from_codex_auth() -> str | None:
    """Return an OpenAI API key from Codex auth.json when present."""
    path = _codex_auth_path()
    if not path.is_file():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(data, dict):
        return None
    return _extract_openai_api_key(data)


def ensure_openai_api_key_from_codex_auth() -> bool:
    """Populate OPENAI_API_KEY from Codex auth.json if it is not already set."""
    if os.getenv("OPENAI_API_KEY"):
        return False

    api_key = load_openai_api_key_from_codex_auth()
    if not api_key:
        return False

    os.environ["OPENAI_API_KEY"] = api_key
    return True
