from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from plotting_functions.common.models import GridResult, LevelResult


def color_level_cumulative_freq(
    grid_result: GridResult,
    *,
    level_count: int = 15,
    output_path: str | Path | None = None,
) -> LevelResult:
    if level_count < 1:
        raise ValueError("level_count must be at least 1.")
    values = pd.to_numeric(grid_result.grid_frame["value"], errors="coerce").dropna().to_numpy(dtype=float)
    if values.size == 0:
        raise ValueError("color_level_cumulative_freq requires at least one numeric value.")
    quantiles = np.linspace(0.0, 1.0, level_count + 1)
    levels = np.quantile(values, quantiles)
    levels_frame = pd.DataFrame({"quantile": quantiles, "level": levels})
    resolved_output = Path(output_path).resolve() if output_path is not None else None
    if resolved_output is not None:
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        levels_frame.to_csv(resolved_output, index=False, encoding="utf-8-sig")
    return LevelResult(
        method="color_level_cumulative_freq",
        levels_frame=levels_frame,
        metadata={"level_count": level_count, "boundary_count": int(len(levels))},
        output_path=resolved_output,
    )
