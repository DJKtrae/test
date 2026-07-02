from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
import re
import sys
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
    max_skills: int = 2
    max_chars_per_skill: int = 500
    max_total_chars: int = 900
    min_score: int = 2
    include_score: bool = False
    include_type: bool = False
    prefer_compact: bool = True
    native_inference: bool = False
    skillx_root: str = ""
    benchmark: str = "appworld"
    embedding_base_url: str = "http://127.0.0.1:7000"
    embedding_model: str = "Qwen3-Embedding-8B"
    embedding_timeout: int = 30
    embedding_api_key_env: str = "SILICONFLOW_API_KEY"
    vector_db_path: str = ""
    similarity_threshold: float = 0.0
    top_k_plans: int = 3
    skills_per_step: int = 4
    max_candidate_skills: int = 12
    enable_plan_rewrite: bool = True
    enable_self_filter: bool = True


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
        max_skills=_positive_int(raw.get("max_skills"), default=2),
        max_chars_per_skill=_positive_int(raw.get("max_chars_per_skill"), default=500),
        max_total_chars=_positive_int(raw.get("max_total_chars"), default=900),
        min_score=_positive_int(raw.get("min_score"), default=2),
        include_score=bool(raw.get("include_score", False)),
        include_type=bool(raw.get("include_type", False)),
        prefer_compact=bool(raw.get("prefer_compact", True)),
        native_inference=bool(raw.get("native_inference", raw.get("use_native_inference", False))),
        skillx_root=str(raw.get("skillx_root") or ""),
        benchmark=str(raw.get("benchmark") or "appworld"),
        embedding_base_url=str(raw.get("embedding_base_url") or "http://127.0.0.1:7000"),
        embedding_model=str(raw.get("embedding_model") or "Qwen3-Embedding-8B"),
        embedding_timeout=_positive_int(raw.get("embedding_timeout"), default=30),
        embedding_api_key_env=str(raw.get("embedding_api_key_env") or "SILICONFLOW_API_KEY"),
        vector_db_path=str(raw.get("vector_db_path") or ""),
        similarity_threshold=_float(raw.get("similarity_threshold"), default=0.0),
        top_k_plans=_positive_int(raw.get("top_k_plans"), default=3),
        skills_per_step=_positive_int(raw.get("skills_per_step"), default=4),
        max_candidate_skills=_positive_int(raw.get("max_candidate_skills"), default=12),
        enable_plan_rewrite=bool(raw.get("enable_plan_rewrite", True)),
        enable_self_filter=bool(raw.get("enable_self_filter", True)),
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
    matches = _dedupe_ranked_entries(_rank_entries(query, entries, min_score=config.min_score))[: config.max_skills]
    if not matches:
        return ""

    if config.prefer_compact:
        return _format_compact_prompt(matches, config)
    return _format_verbose_prompt(matches, config)


async def aload_matching_prompt_section(query: str, app_config: Any | None, *, model: Any | None = None) -> str:
    config = config_from_app_config(app_config)
    if not config.native_inference:
        return load_matching_prompt_section(query, app_config)
    try:
        return await _aload_native_prompt_section(query, config, model=model)
    except Exception:
        logger.exception("Native SkillX inference failed; falling back to compact lexical retrieval")
        return load_matching_prompt_section(query, app_config)


def load_matching_prompt_section_with_model(query: str, app_config: Any | None, *, model: Any | None = None) -> str:
    config = config_from_app_config(app_config)
    if not config.native_inference:
        return load_matching_prompt_section(query, app_config)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        try:
            return asyncio.run(_aload_native_prompt_section(query, config, model=model))
        except Exception:
            logger.exception("Native SkillX inference failed; falling back to compact lexical retrieval")
            return load_matching_prompt_section(query, app_config)
    logger.warning("Native SkillX sync inference requested inside a running event loop; using compact lexical retrieval")
    return load_matching_prompt_section(query, app_config)


def _format_compact_prompt(matches: list[tuple[int, SkillXEntry]], config: SkillXConfig) -> str:
    lines = ["<skillx>", "Relevant prior-skill hints. Use only available DeerFlow tools."]
    closing = "</skillx>"
    for score, entry in matches:
        prefix_parts = [entry.name]
        if config.include_type:
            prefix_parts.append(entry.skill_type)
        if config.include_score:
            prefix_parts.append(f"score={score}")
        tools = f" tools={','.join(entry.tools)}" if entry.tools else ""
        prefix = f"- {' | '.join(prefix_parts)}{tools}: "
        used = len("\n".join([*lines, closing]))
        remaining = config.max_total_chars - used - len(prefix) - 1
        if remaining <= 24:
            break
        detail = _compact_entry_text(entry, min(config.max_chars_per_skill, remaining))
        candidate_lines = [*lines, f"{prefix}{detail}", closing]
        if len("\n".join(candidate_lines)) > config.max_total_chars:
            break
        lines.append(f"{prefix}{detail}")
    lines.append(closing)
    return "\n".join(lines)


def _compact_entry_text(entry: SkillXEntry, max_chars: int) -> str:
    parts = []
    content = entry.content.strip()
    document = entry.document.strip()
    if content:
        parts.append(content)
    if document and document not in content:
        parts.append(document)
    text = " ".join(parts)
    text = re.sub(r"\s+", " ", text).strip()
    return _truncate(text, max_chars)


def _format_verbose_prompt(matches: list[tuple[int, SkillXEntry]], config: SkillXConfig) -> str:
    blocks = []
    for score, entry in matches:
        document = _truncate(entry.document, config.max_chars_per_skill)
        content = _truncate(entry.content, config.max_chars_per_skill)
        tools = ", ".join(entry.tools) if entry.tools else "none"
        block = [
            "<skillx_skill>",
            f"<name>{_escape_tag_text(entry.name)}</name>",
        ]
        if config.include_type:
            block.append(f"<type>{_escape_tag_text(entry.skill_type)}</type>")
        if config.include_score:
            block.append(f"<score>{score}</score>")
        block.extend(
            [
                f"<tools>{_escape_tag_text(tools)}</tools>",
                f"<document>{_escape_tag_text(document)}</document>",
                f"<content>{_escape_tag_text(content)}</content>",
                "</skillx_skill>",
            ]
        )
        blocks.append("\n".join(block))

    return _truncate(
        "\n".join(
            [
                "<skillx_context>",
                "Relevant prior-skill hints. Use only available DeerFlow tools.",
                *blocks,
                "</skillx_context>",
            ]
        ),
        config.max_total_chars,
    )


def _positive_int(value: Any, *, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _float(value: Any, *, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _resolve_library_path(raw_path: str) -> Path | None:
    path = Path(raw_path).expanduser()
    candidates = [path] if path.is_absolute() else [Path.cwd() / path, Path.cwd().parent / path]
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.is_file() or resolved.is_dir():
            return resolved
    return None


def _resolve_optional_repo_path(raw_path: str) -> str | None:
    if not raw_path:
        return None
    path = Path(raw_path).expanduser()
    candidates = [path] if path.is_absolute() else [Path.cwd() / path, Path.cwd().parent / path]
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.exists() or resolved.parent.exists():
            return str(resolved)
    return str(path)


@lru_cache(maxsize=8)
def _load_entries(library_path: str) -> tuple[SkillXEntry, ...]:
    path = Path(library_path)
    if path.is_dir():
        return _load_entries_from_directory(path)
    payload = _read_json(path)
    return _entries_from_payload(payload)


def _load_entries_from_directory(path: Path) -> tuple[SkillXEntry, ...]:
    library_file = path / "extraction_skill_library.json"
    if library_file.is_file():
        return _entries_from_payload(_read_json(library_file))

    skills_file = path / "func_atomic_skills.json"
    plan_file = path / "plan.json"
    if skills_file.is_file() or plan_file.is_file():
        return _entries_from_split_files(skills_file if skills_file.is_file() else None, plan_file if plan_file.is_file() else None)

    logger.warning("SkillX directory does not contain a supported library shape: %s", path)
    return ()


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Failed to load SkillX library: %s", path)
        return None


def _entries_from_payload(payload: Any) -> tuple[SkillXEntry, ...]:
    if isinstance(payload, list):
        return _entries_from_skill_items(payload, skill_type="functional")

    skills = payload.get("skills") if isinstance(payload, dict) else None
    if not isinstance(skills, dict):
        return ()

    entries: list[SkillXEntry] = []
    entries.extend(_planning_entries(skills.get("planning")))

    for skill_type in ("functional", "atomic"):
        items = skills.get(skill_type)
        if isinstance(items, list):
            entries.extend(_entries_from_skill_items(items, skill_type=skill_type))
    return tuple(entries)


def _entries_from_split_files(skills_file: Path | None, plan_file: Path | None) -> tuple[SkillXEntry, ...]:
    entries: list[SkillXEntry] = []
    if plan_file is not None:
        plan_payload = _read_json(plan_file)
        plans = plan_payload.get("plan") if isinstance(plan_payload, dict) and isinstance(plan_payload.get("plan"), dict) else plan_payload
        entries.extend(_planning_entries(plans))
    if skills_file is not None:
        entries.extend(_entries_from_skill_items(_read_json(skills_file), skill_type="functional"))
    return tuple(entries)


def _planning_entries(planning: Any) -> list[SkillXEntry]:
    if not isinstance(planning, dict):
        return []

    entries: list[SkillXEntry] = []
    for key, value in planning.items():
        if isinstance(value, dict):
            task = str(value.get("task") or key)
            plan = str(value.get("plan") or value.get("content") or "")
            metadata = _dict_or_empty(value.get("metadata"))
        else:
            task = str(key)
            plan = str(value)
            metadata = {}
        entries.append(
            SkillXEntry(
                name=task,
                skill_type="planning",
                document=task,
                content=plan,
                tools=(),
                metadata=metadata,
            )
        )
    return entries


def _entries_from_skill_items(items: Any, *, skill_type: str) -> tuple[SkillXEntry, ...]:
    if not isinstance(items, list):
        return ()

    entries: list[SkillXEntry] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        skill = item.get("skill") if isinstance(item.get("skill"), dict) else item
        name = str(skill.get("name") or "").strip()
        if not name:
            continue
        metadata = _dict_or_empty(skill.get("metadata"))
        metadata.update(_dict_or_empty(item.get("metadata")))
        inferred_type = str(metadata.get("skill_type") or skill_type)
        entries.append(
            SkillXEntry(
                name=name,
                skill_type=inferred_type,
                document=str(skill.get("document") or ""),
                content=str(skill.get("content") or ""),
                tools=tuple(str(tool) for tool in skill.get("tools") or [] if isinstance(tool, str)),
                metadata=metadata,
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


def _dedupe_ranked_entries(ranked: list[tuple[int, SkillXEntry]]) -> list[tuple[int, SkillXEntry]]:
    kept: list[tuple[int, SkillXEntry]] = []
    seen_names: set[str] = set()
    seen_signatures: set[str] = set()
    for score, entry in ranked:
        normalized_name = entry.name.lower().strip()
        signature = _entry_signature(entry)
        if normalized_name in seen_names or signature in seen_signatures:
            continue
        seen_names.add(normalized_name)
        seen_signatures.add(signature)
        kept.append((score, entry))
    return kept


def _entry_signature(entry: SkillXEntry) -> str:
    terms = sorted(_terms(" ".join([entry.document, entry.content, " ".join(entry.tools)])))
    return " ".join(terms[:24])


def _terms(text: str) -> set[str]:
    return {token.lower() for token in _WORD_RE.findall(text) if len(token) >= 2}


def _truncate(text: str, max_chars: int) -> str:
    text = text.strip()
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 20].rstrip() + "\n[truncated]"


def _escape_tag_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


async def _aload_native_prompt_section(query: str, config: SkillXConfig, *, model: Any | None) -> str:
    if not config.enabled or not config.library_path or not query.strip():
        return ""
    library_path = _resolve_library_path(config.library_path)
    if library_path is None:
        logger.warning("SkillX library path does not exist: %s", config.library_path)
        return ""

    skillx_root = _resolve_skillx_root(config, library_path)
    if skillx_root is None:
        logger.warning("Cannot resolve SkillX package root for native inference")
        return load_matching_prompt_section(query, _config_namespace(config))

    _load_skillx_package(str(skillx_root))
    from skillx_deerflow_native.core.skill import SkillLibrary
    from skillx_deerflow_native.inference.embedding_service import EmbeddingService
    from skillx_deerflow_native.inference.plan_rewriter import PlanRewriteService
    from skillx_deerflow_native.inference.retriever import SkillRetriever, SkillSelfFilter

    skill_library = SkillLibrary.load(str(_native_library_file(library_path)))
    embedding_service = EmbeddingService(
        base_url=config.embedding_base_url,
        model=config.embedding_model,
        timeout=config.embedding_timeout,
        api_key_env=config.embedding_api_key_env,
    )
    retriever = SkillRetriever(
        skill_library=skill_library,
        embedding_service=embedding_service,
        similarity_threshold=config.similarity_threshold,
        vector_db_path=_resolve_optional_repo_path(config.vector_db_path),
    )
    llm = _SkillXLLMAdapter(model) if model is not None else None

    retrieved_plans: list[dict[str, Any]] = []
    pseudo_plan = ""
    if llm is not None:
        plan_service = PlanRewriteService(
            llm=llm,
            retriever=retriever,
            benchmark=config.benchmark,
            enable_rewrite=config.enable_plan_rewrite,
            top_k_plans=config.top_k_plans,
            verbose=False,
        )
        plan_result = await plan_service.get_pseudo_plan(task=query)
        retrieved_plans = list(plan_result.get("retrieved_plans") or [])
        pseudo_plan = str(plan_result.get("pseudo_plan") or "")
    else:
        retrieved_plans = await retriever.retrieve_plan(task=query, top_k=config.top_k_plans)
        pseudo_plan = str(retrieved_plans[0].get("plan") or "") if retrieved_plans else ""

    retrieval_query = pseudo_plan or query
    candidates = await retriever.retrieve_skills_for_plan(
        plan=retrieval_query,
        skills_per_step=config.skills_per_step,
    )
    if not candidates:
        candidates = await retriever.retrieve_skills(
            query=query,
            skill_type="all",
            top_k=config.max_candidate_skills,
        )
    candidates = _dedupe_skill_dicts(candidates)[: config.max_candidate_skills]

    selected = candidates
    if llm is not None and config.enable_self_filter and candidates:
        selector = SkillSelfFilter(llm=llm, benchmark=config.benchmark, verbose=False)
        selected = await selector.filter(task=query, plan=retrieval_query, skills=candidates)
        selected = _dedupe_skill_dicts(selected or candidates)

    if not selected:
        return ""
    return _format_native_prompt(selected[: config.max_skills], retrieved_plans, config)


def _resolve_skillx_root(config: SkillXConfig, library_path: Path) -> Path | None:
    candidates: list[Path] = []
    if config.skillx_root:
        root = Path(config.skillx_root).expanduser()
        candidates.append(root if root.is_absolute() else Path.cwd() / root)
        candidates.append(root if root.is_absolute() else Path.cwd().parent / root)
    for parent in [library_path, *library_path.parents]:
        if parent.name == "SkillX-main":
            candidates.append(parent)
    for candidate in candidates:
        resolved = candidate.resolve()
        if (resolved / "__init__.py").is_file() and (resolved / "inference").is_dir():
            return resolved
    return None


def _native_library_file(path: Path) -> Path:
    if path.is_dir():
        candidate = path / "extraction_skill_library.json"
        if candidate.is_file():
            return candidate
    return path


@lru_cache(maxsize=2)
def _load_skillx_package(skillx_root: str) -> None:
    package_name = "skillx_deerflow_native"
    existing = sys.modules.get(package_name)
    if existing is not None:
        return
    root = Path(skillx_root)
    spec = importlib.util.spec_from_file_location(
        package_name,
        root / "__init__.py",
        submodule_search_locations=[str(root)],
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load SkillX package from {root}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[package_name] = module
    spec.loader.exec_module(module)


class _SkillXLLMAdapter:
    def __init__(self, model: Any) -> None:
        self._model = model

    async def ainvoke(self, messages: Any = None, **kwargs: Any) -> str:
        kwargs.pop("regex_extractor", None)
        response = await self._model.ainvoke(messages)
        return _message_content(response)

    async def generate(self, prompt: str) -> str:
        return await self.ainvoke([{"role": "user", "content": prompt}])

    def invoke(self, messages: Any = None, **kwargs: Any) -> str:
        kwargs.pop("regex_extractor", None)
        response = self._model.invoke(messages)
        return _message_content(response)

    def chat(self, messages: Any = None, **kwargs: Any) -> str:
        return self.invoke(messages, **kwargs)


def _message_content(response: Any) -> str:
    if isinstance(response, str):
        return response
    if isinstance(response, dict):
        return str(response.get("content") or "")
    return str(getattr(response, "content", "") or "")


def _dedupe_skill_dicts(skills: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    seen: set[str] = set()
    for skill in skills:
        name = str(skill.get("name") or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        kept.append(skill)
    return kept


def _format_native_prompt(skills: list[dict[str, Any]], retrieved_plans: list[dict[str, Any]], config: SkillXConfig) -> str:
    lines = [
        "<skillx>",
        "Selected SkillX skills from native plan->pseudo-plan->skill retrieval. The pseudo-plan was used only for retrieval and is not injected.",
    ]
    if retrieved_plans:
        plan = retrieved_plans[0]
        similarity = plan.get("similarity")
        similarity_text = f" similarity={similarity:.6f}" if isinstance(similarity, float) else ""
        lines.append(f"Planning reference: {plan.get('matched_query') or plan.get('task')}{similarity_text}")
    closing = "</skillx>"
    for skill in skills:
        name = str(skill.get("name") or "").strip()
        skill_type = str(skill.get("skill_type") or "")
        tools = ",".join(str(tool) for tool in skill.get("tools") or [])
        similarity = skill.get("similarity")
        meta = []
        if skill_type:
            meta.append(f"type={skill_type}")
        if tools:
            meta.append(f"tools={tools}")
        if isinstance(similarity, float):
            meta.append(f"similarity={similarity:.6f}")
        prefix = f"- {name}"
        if meta:
            prefix += f" ({'; '.join(meta)})"
        prefix += ": "
        used = len("\n".join([*lines, closing]))
        remaining = config.max_total_chars - used - len(prefix) - 1
        if remaining <= 24:
            break
        detail = _truncate(
            re.sub(r"\s+", " ", " ".join([str(skill.get("document") or ""), str(skill.get("content") or "")])).strip(),
            min(config.max_chars_per_skill, remaining),
        )
        lines.append(f"{prefix}{detail}")
    lines.append(closing)
    return "\n".join(lines)


def _config_namespace(config: SkillXConfig) -> Any:
    class _Namespace:
        skillx = {
            "enabled": config.enabled,
            "library_path": config.library_path,
            "max_skills": config.max_skills,
            "max_chars_per_skill": config.max_chars_per_skill,
            "max_total_chars": config.max_total_chars,
            "min_score": config.min_score,
            "include_score": config.include_score,
            "include_type": config.include_type,
            "prefer_compact": config.prefer_compact,
            "embedding_api_key_env": config.embedding_api_key_env,
            "vector_db_path": config.vector_db_path,
        }

    return _Namespace()
