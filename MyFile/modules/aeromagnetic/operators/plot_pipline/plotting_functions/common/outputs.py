from __future__ import annotations

from pathlib import Path
from typing import Any


def ensure_output_dir(output_dir: str | Path) -> Path:
    path = Path(output_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def summarize_output(path: str | Path, **metadata: Any) -> dict[str, Any]:
    return {
        "path": str(Path(path).resolve()),
        **metadata,
    }
