from __future__ import annotations

from pathlib import Path
from typing import Sequence

import pandas as pd

from plotting_functions.common.models import LevelResult


def color_level_manual(
    level_values: Sequence[float],
    *,
    level_count: int,
    output_path: str | Path | None = None,
) -> LevelResult:
    if level_count < 1:
        raise ValueError("level_count must be at least 1.")
    if len(level_values) != level_count + 1:
        raise ValueError("level_count must equal len(level_values) - 1 because N levels require N+1 boundaries.")

    levels = [float(value) for value in level_values]
    if any(levels[index] >= levels[index + 1] for index in range(len(levels) - 1)):
        raise ValueError("level_values must be strictly increasing.")

    levels_frame = pd.DataFrame({"boundary_index": range(len(levels)), "level": levels})
    resolved_output = Path(output_path).resolve() if output_path is not None else None
    if resolved_output is not None:
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        levels_frame.to_csv(resolved_output, index=False, encoding="utf-8-sig")

    return LevelResult(
        method="color_level_manual",
        levels_frame=levels_frame,
        metadata={"level_count": level_count, "boundary_count": len(levels)},
        output_path=resolved_output,
    )
