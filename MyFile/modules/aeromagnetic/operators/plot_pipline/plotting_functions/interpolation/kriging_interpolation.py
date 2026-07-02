from __future__ import annotations

from pathlib import Path

import numpy as np

from plotting_functions.common.models import GridResult, LoadedDataset
from plotting_functions.interpolation.mesh_generation import mesh_generation

try:
    from pykrige.ok import OrdinaryKriging
except ImportError as exc:  # pragma: no cover - depends on optional dependency
    OrdinaryKriging = None
    _PYKRIGE_IMPORT_ERROR = exc


def kriging_interpolation(
    dataset: LoadedDataset,
    *,
    grid_points_x: int = 200,
    grid_points_y: int = 200,
    variogram_model: str = "spherical",
    output_path: str | Path | None = None,
) -> GridResult:
    if OrdinaryKriging is None:
        raise ImportError(
            "kriging_interpolation requires pykrige. Install pykrige to enable kriging interpolation."
        ) from _PYKRIGE_IMPORT_ERROR

    mesh = mesh_generation(dataset, grid_points_x=grid_points_x, grid_points_y=grid_points_y)
    points = dataset.points_frame[["x", "y", "value"]].to_numpy(dtype=float)
    x_values = points[:, 0]
    y_values = points[:, 1]
    z_values = points[:, 2]
    query_x = mesh.grid_frame["x"].to_numpy(dtype=float)
    query_y = mesh.grid_frame["y"].to_numpy(dtype=float)

    kriging = OrdinaryKriging(
        x_values,
        y_values,
        z_values,
        variogram_model=variogram_model,
        verbose=False,
        enable_plotting=False,
        coordinates_type="euclidean",
    )
    grid_values, variance = kriging.execute("points", query_x, query_y)
    grid_values = np.asarray(grid_values, dtype=float).reshape(-1)
    variance = np.asarray(variance, dtype=float).reshape(-1)

    grid_frame = mesh.grid_frame.copy()
    grid_frame["value"] = grid_values
    resolved_output = Path(output_path).resolve() if output_path is not None else None
    if resolved_output is not None:
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        grid_frame.to_csv(resolved_output, index=False, encoding="utf-8-sig")
    return GridResult(
        method="kriging_interpolation",
        points_frame=dataset.points_frame.copy(),
        grid_frame=grid_frame,
        metadata={
            "grid_points_x": grid_points_x,
            "grid_points_y": grid_points_y,
            "variogram_model": variogram_model,
            "varianceMean": float(np.nanmean(variance)) if variance.size else None,
        },
        output_path=resolved_output,
    )
