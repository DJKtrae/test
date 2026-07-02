#!/usr/bin/env python3
"""Build a persisted SkillX vector DB for native inference retrieval."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any


def repo_root_from_script() -> Path:
    return Path(__file__).resolve().parents[2]


def parse_skillx_config(config_path: Path) -> dict[str, Any]:
    text = config_path.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^skillx:\n(?P<body>(?:^[ \t]+.*\n?)*)", text)
    if not match:
        raise RuntimeError(f"Missing skillx block in {config_path}")
    result: dict[str, Any] = {}
    for raw_line in match.group("body").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip().strip("\"'")
        if value.lower() in {"true", "false"}:
            parsed: Any = value.lower() == "true"
        else:
            try:
                parsed = int(value)
            except ValueError:
                try:
                    parsed = float(value)
                except ValueError:
                    parsed = value
        result[key.strip()] = parsed
    return result


def resolve_repo_path(root: Path, value: str | Path | None) -> Path | None:
    if not value:
        return None
    path = Path(value).expanduser()
    return path if path.is_absolute() else root / path


def load_skillx_package(skillx_root: Path) -> None:
    package_name = "skillx_vector_build"
    if package_name in sys.modules:
        return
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


def native_library_file(path: Path) -> Path:
    if path.is_dir():
        candidate = path / "extraction_skill_library.json"
        if candidate.is_file():
            return candidate
    if path.is_file():
        return path
    raise RuntimeError(f"Unsupported SkillX library path: {path}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    root = repo_root_from_script()
    parser = argparse.ArgumentParser(description="Build SkillX vector DB from the configured library.")
    parser.add_argument("--config", type=Path, default=root / "config.yaml")
    parser.add_argument("--library-path", type=Path, help="SkillX extraction_skill_library.json or output directory.")
    parser.add_argument("--skillx-root", type=Path, help="SkillX source root.")
    parser.add_argument("--out-dir", type=Path, help="Vector DB output directory.")
    parser.add_argument("--base-url", help="Embedding endpoint. SiliconFlow uses https://api.siliconflow.cn/v1/embeddings.")
    parser.add_argument("--model", help="Embedding model name.")
    parser.add_argument("--api-key-env", default=None, help="Environment variable containing the embedding API key.")
    parser.add_argument("--timeout", type=int, default=None)
    parser.add_argument("--probe", action="store_true", help="Probe embedding service with a short text before building.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = repo_root_from_script()
    args = parse_args(argv)
    config = parse_skillx_config(args.config)

    library_path = resolve_repo_path(root, args.library_path or config.get("library_path"))
    skillx_root = resolve_repo_path(root, args.skillx_root or config.get("skillx_root") or "MyFile/SkillX-main")
    out_dir = resolve_repo_path(root, args.out_dir or config.get("vector_db_path"))
    if out_dir is None:
        out_dir = root / "MyFile/SkillX-main/skillx_db/aeromagnetic-contour/vector-db/current"
    base_url = args.base_url or str(config.get("embedding_base_url") or "https://api.siliconflow.cn/v1/embeddings")
    model = args.model or str(config.get("embedding_model") or "Qwen/Qwen3-VL-Embedding-8B")
    api_key_env = args.api_key_env or str(config.get("embedding_api_key_env") or "SILICONFLOW_API_KEY")
    timeout = args.timeout or int(config.get("embedding_timeout") or 30)

    if library_path is None or not library_path.exists():
        raise RuntimeError(f"SkillX library path does not exist: {library_path}")
    if skillx_root is None or not (skillx_root / "__init__.py").is_file():
        raise RuntimeError(f"SkillX root is invalid: {skillx_root}")
    if not os.environ.get(api_key_env):
        raise RuntimeError(f"Missing embedding API key environment variable: {api_key_env}")

    load_skillx_package(skillx_root)
    from skillx_vector_build.core.skill import SkillLibrary
    from skillx_vector_build.inference.embedding_service import EmbeddingService
    from skillx_vector_build.inference.retriever import save_vector_db

    library_file = native_library_file(library_path)
    library = SkillLibrary.load(str(library_file))
    embedding_service = EmbeddingService(
        base_url=base_url,
        model=model,
        timeout=timeout,
        api_key_env=api_key_env,
    )

    if args.probe:
        probe = embedding_service.encode(["Hello, world!"], use_cache=False)
        if probe.size == 0 or not probe.any():
            raise RuntimeError("Embedding probe returned an empty or zero vector")
        print(json.dumps({"probe_shape": list(probe.shape), "probe_nonzero": bool(probe.any())}, ensure_ascii=False))

    manifest = save_vector_db(
        skill_library=library,
        embedding_service=embedding_service,
        output_dir=str(out_dir),
        library_path=str(library_file),
    )
    print(json.dumps({"vector_db": str(out_dir), "manifest": manifest}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
