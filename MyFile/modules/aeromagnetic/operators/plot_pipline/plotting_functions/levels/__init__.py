from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Sequence

from plotting_functions.common.models import GridResult, LevelResult

from .color_level_cumulative_freq import color_level_cumulative_freq
from .color_level_log_interval import color_level_log_interval
from .color_level_manual import color_level_manual

LevelFunction = Callable[..., LevelResult]

_LEVEL_METHODS: dict[str, LevelFunction] = {
    "cumulative_freq": color_level_cumulative_freq,
    "log_interval": color_level_log_interval,
    "manual": color_level_manual,
}


def get_level_function(method: str) -> LevelFunction:
    key = str(method).strip().lower()
    if key == "color_level_cumulative_freq":
        key = "cumulative_freq"
    elif key == "color_level_log_interval":
        key = "log_interval"
    elif key == "color_level_manual":
        key = "manual"
    try:
        return _LEVEL_METHODS[key]
    except KeyError as exc:
        raise ValueError(f"Unsupported level method: {method}") from exc


def run_levels(
    method: str,
    grid_result: GridResult | None = None,
    *,
    level_count: int = 15,
    level_values: Sequence[float] | None = None,
    output_path: str | Path | None = None,
) -> LevelResult:
    method_key = str(method).strip().lower()
    if method_key in {"manual", "color_level_manual"}:
        if level_values is None:
            raise ValueError("level_values is required for manual level method.")
        return color_level_manual(level_values, level_count=level_count, output_path=output_path)
    if grid_result is None:
        raise ValueError(f"grid_result is required for level method '{method}'.")
    fn = get_level_function(method)
    return fn(grid_result, level_count=level_count, output_path=output_path)


__all__ = [
    "color_level_cumulative_freq",
    "color_level_log_interval",
    "color_level_manual",
    "get_level_function",
    "run_levels",
]
