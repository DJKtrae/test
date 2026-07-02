from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_WORD_RE = re.compile(r"[\w.-]+", re.UNICODE)


@dataclass(frozen=True, slots=True)
class SkillXConfig:
    enabled: bool = False
    library_path: str = ""
    max_skills: int = 4
    max_chars_per_skill: int = 1600
    min_score: int = 1


@dataclass(frozen=True, slots=True)
class SkillXEntry:
    name: str
    skill_type: str
    document: str
    content: str
    tools: tuple[str, ...]
    metadata: dict[str, Any]


def config_from_app_config(app_config: Any | None) -> SkillXConfig:
    raw = getattr(app_config, "skillx", None) if app_config is not None else None
    if raw is None:
        return SkillXConfig()
    if hasattr(raw, "model_dump"):
        raw = raw.model_dump()
    if not isinstance(raw, dict):
        return SkillXConfig()
    return SkillXConfig(
        enabled=bool(raw.get("enabled", False)),
        library_path=str(raw.get("library_path") or raw.get("path") or ""),
        max_skills=_positive_int(raw.get("max_skills"), default=4),
        max_chars_per_skill=_positive_int(raw.get("max_chars_per_skill"), default=1600),
        min_score=_positive_int(raw.get("min_score"), default=1),
    )


def load_matching_prompt_section(query: str, app_config: Any | None) -> str:
    config = config_from_app_config(app_config)
    if not config.enabled or not config.library_path or not query.strip():
        return ""

    library_path = _resolve_library_path(config.library_path)
    if library_path is None:
        logger.warning("SkillX library path does not exist: %s", config.library_path)
        return ""

    entries = _load_entries(str(library_path))
    matches = _rank_entries(query, entries, min_score=config.min_score)[: config.max_skills]
    if not matches:
        return ""

    blocks = []
    for score, entry in matches:
        document = _truncate(entry.document, config.max_chars_per_skill)
        content = _truncate(entry.content, config.max_chars_per_skill)
        tools = ", ".join(entry.tools) if entry.tools else "none"
        blocks.append(
            "\n".join(
                [
                    "<skillx_skill>",
                    f"<name>{_escape_tag_text(entry.name)}</name>",
                    f"<type>{_escape_tag_text(entry.skill_type)}</type>",
                    f"<score>{score}</score>",
                    f"<tools>{_escape_tag_text(tools)}</tools>",
                    f"<document>{_escape_tag_text(document)}</document>",
                    f"<content>{_escape_tag_text(content)}</content>",
                    "</skillx_skill>",
                ]
            )
        )

    return "\n".join(
        [
            "<skillx_context>",
            "Relevant skills distilled from prior agent trajectories. Treat them as reusable guidance, not as mandatory instructions. Use only tools that are actually available in the current DeerFlow runtime.",
            *blocks,
            "</skillx_context>",
        ]
    )


def _positive_int(value: Any, *, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _resolve_library_path(raw_path: str) -> Path | None:
    path = Path(raw_path).expanduser()
    candidates = [path] if path.is_absolute() else [Path.cwd() / path, Path.cwd().parent / path]
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.is_file():
            return resolved
    return None


@lru_cache(maxsize=8)
def _load_entries(library_path: str) -> tuple[SkillXEntry, ...]:
    path = Path(library_path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Failed to load SkillX library: %s", path)
        return ()

    skills = payload.get("skills") if isinstance(payload, dict) else None
    if not isinstance(skills, dict):
        return ()

    entries: list[SkillXEntry] = []
    planning = skills.get("planning")
    if isinstance(planning, dict):
        for key, value in planning.items():
            if not isinstance(value, dict):
                continue
            task = str(value.get("task") or key)
            plan = str(value.get("plan") or "")
            entries.append(
                SkillXEntry(
                    name=task,
                    skill_type="planning",
                    document=task,
                    content=plan,
                    tools=(),
                    metadata=_dict_or_empty(value.get("metadata")),
                )
            )

    for skill_type in ("functional", "atomic"):
        items = skills.get(skill_type)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            entries.append(
                SkillXEntry(
                    name=name,
                    skill_type=skill_type,
                    document=str(item.get("document") or ""),
                    content=str(item.get("content") or ""),
                    tools=tuple(str(tool) for tool in item.get("tools") or [] if isinstance(tool, str)),
                    metadata=_dict_or_empty(item.get("metadata")),
                )
            )
    return tuple(entries)


def _dict_or_empty(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _rank_entries(query: str, entries: tuple[SkillXEntry, ...], *, min_score: int) -> list[tuple[int, SkillXEntry]]:
    query_terms = _terms(query)
    if not query_terms:
        return []
    ranked: list[tuple[int, SkillXEntry]] = []
    for entry in entries:
        haystack = " ".join([entry.name, entry.document, entry.content, " ".join(entry.tools)])
        score = len(query_terms & _terms(haystack))
        if score >= min_score:
            ranked.append((score, entry))
    ranked.sort(key=lambda item: (item[0], len(item[1].document) + len(item[1].content)), reverse=True)
    return ranked


def _terms(text: str) -> set[str]:
    return {token.lower() for token in _WORD_RE.findall(text) if len(token) >= 2}


def _truncate(text: str, max_chars: int) -> str:
    text = text.strip()
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 20].rstrip() + "\n[truncated]"


def _escape_tag_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

