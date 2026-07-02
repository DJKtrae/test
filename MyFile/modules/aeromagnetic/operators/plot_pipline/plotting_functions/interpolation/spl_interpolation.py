from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.interpolate import SmoothBivariateSpline, griddata

from plotting_functions.common.models import GridResult, LoadedDataset
from plotting_functions.interpolation.mesh_generation import mesh_generation


def spl_interpolation(
    dataset: LoadedDataset,
    *,
    grid_points_x: int = 200,
    grid_points_y: int = 200,
    smoothing_factor: float | None = None,
    output_path: str | Path | None = None,
) -> GridResult:
    mesh = mesh_generation(dataset, grid_points_x=grid_points_x, grid_points_y=grid_points_y)
    points = dataset.points_frame[["x", "y", "value"]].to_numpy(dtype=float)
    x_values = points[:, 0]
    y_values = points[:, 1]
    z_values = points[:, 2]
    query_x = mesh.grid_frame["x"].to_numpy(dtype=float)
    query_y = mesh.grid_frame["y"].to_numpy(dtype=float)

    metadata: dict[str, object] = {
        "grid_points_x": grid_points_x,
        "grid_points_y": grid_points_y,
        "smoothing_factor": smoothing_factor,
    }

    try:
        unique_x = len(np.unique(x_values))
        unique_y = len(np.unique(y_values))
        kx = min(3, max(1, unique_x - 1))
        ky = min(3, max(1, unique_y - 1))
        spline = SmoothBivariateSpline(x_values, y_values, z_values, kx=kx, ky=ky, s=smoothing_factor)
        grid_values = spline.ev(query_x, query_y)
        metadata["kx"] = kx
        metadata["ky"] = ky
        metadata["fallback"] = "smooth_bivariate_spline"
    except Exception as exc:
        grid_values = griddata((x_values, y_values), z_values, (query_x, query_y), method="linear")
        metadata["fallback"] = "griddata_linear"
        metadata["fitWarning"] = str(exc)
        if np.isnan(grid_values).any():
            nearest_values = griddata((x_values, y_values), z_values, (query_x, query_y), method="nearest")
            grid_values = np.where(np.isnan(grid_values), nearest_values, grid_values)
            metadata["fallback"] = "griddata_linear_then_nearest"

    grid_frame = mesh.grid_frame.copy()
    grid_frame["value"] = np.asarray(grid_values, dtype=float)
    resolved_output = Path(output_path).resolve() if output_path is not None else None
    if resolved_output is not None:
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        grid_frame.to_csv(resolved_output, index=False, encoding="utf-8-sig")
    return GridResult(
        method="spl_interpolation",
        points_frame=dataset.points_frame.copy(),
        grid_frame=grid_frame,
        metadata=metadata,
        output_path=resolved_output,
    )
