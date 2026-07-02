from __future__ import annotations

from pathlib import Path

from scipy.interpolate import griddata

from plotting_functions.common.models import GridResult, LoadedDataset
from plotting_functions.interpolation.mesh_generation import mesh_generation


def cubic_interpolation(
    dataset: LoadedDataset,
    *,
    grid_points_x: int = 200,
    grid_points_y: int = 200,
    output_path: str | Path | None = None,
) -> GridResult:
    mesh = mesh_generation(dataset, grid_points_x=grid_points_x, grid_points_y=grid_points_y)
    x_values = dataset.points_frame["x"].to_numpy(dtype=float)
    y_values = dataset.points_frame["y"].to_numpy(dtype=float)
    z_values = dataset.points_frame["value"].to_numpy(dtype=float)
    grid_z = griddata(
        (x_values, y_values),
        z_values,
        (mesh.grid_frame["x"].to_numpy(), mesh.grid_frame["y"].to_numpy()),
        method="cubic",
    )
    grid_frame = mesh.grid_frame.copy()
    grid_frame["value"] = grid_z
    resolved_output = Path(output_path).resolve() if output_path is not None else None
    if resolved_output is not None:
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        grid_frame.to_csv(resolved_output, index=False, encoding="utf-8-sig")
    return GridResult(
        method="cubic_interpolation",
        points_frame=dataset.points_frame.copy(),
        grid_frame=grid_frame,
        metadata={"grid_points_x": grid_points_x, "grid_points_y": grid_points_y},
        output_path=resolved_output,
    )
