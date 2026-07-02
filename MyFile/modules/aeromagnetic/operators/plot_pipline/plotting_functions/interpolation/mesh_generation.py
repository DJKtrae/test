from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from plotting_functions.common.models import GridResult, LoadedDataset


def mesh_generation(
    dataset: LoadedDataset,
    *,
    grid_points_x: int = 200,
    grid_points_y: int = 200,
    output_path: str | Path | None = None,
) -> GridResult:
    x_values = dataset.points_frame["x"].to_numpy(dtype=float)
    y_values = dataset.points_frame["y"].to_numpy(dtype=float)
    grid_x, grid_y = np.mgrid[
        x_values.min():x_values.max():complex(grid_points_x),
        y_values.min():y_values.max():complex(grid_points_y),
    ]
    grid_frame = pd.DataFrame({"x": grid_x.ravel(), "y": grid_y.ravel()})
    resolved_output = Path(output_path).resolve() if output_path is not None else None
    if resolved_output is not None:
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        grid_frame.to_csv(resolved_output, index=False, encoding="utf-8-sig")
    return GridResult(
        method="mesh_generation",
        points_frame=dataset.points_frame.copy(),
        grid_frame=grid_frame,
        metadata={"grid_points_x": grid_points_x, "grid_points_y": grid_points_y},
        output_path=resolved_output,
    )
