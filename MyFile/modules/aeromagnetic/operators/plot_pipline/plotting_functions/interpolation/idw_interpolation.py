from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from plotting_functions.common.models import GridResult, LoadedDataset
from plotting_functions.interpolation.mesh_generation import mesh_generation


def idw_interpolation(
    dataset: LoadedDataset,
    *,
    grid_points_x: int = 200,
    grid_points_y: int = 200,
    power: float = 2.0,
    neighbors: int = 12,
    output_path: str | Path | None = None,
) -> GridResult:
    mesh = mesh_generation(dataset, grid_points_x=grid_points_x, grid_points_y=grid_points_y)
    points = dataset.points_frame[["x", "y", "value"]].to_numpy(dtype=float)
    coordinates = points[:, :2]
    values = points[:, 2]

    neighbor_count = min(max(1, neighbors), len(coordinates))
    tree = cKDTree(coordinates)
    query_points = mesh.grid_frame[["x", "y"]].to_numpy(dtype=float)
    distances, indices = tree.query(query_points, k=neighbor_count)
    if neighbor_count == 1:
        distances = distances[:, np.newaxis]
        indices = indices[:, np.newaxis]

    grid_values = np.empty(len(query_points), dtype=float)
    exact_mask = distances == 0
    has_exact = exact_mask.any(axis=1)
    if has_exact.any():
        exact_values = values[indices[has_exact]]
        exact_values = np.where(exact_mask[has_exact], exact_values, np.nan)
        grid_values[has_exact] = np.nanmean(exact_values, axis=1)

    non_exact = ~has_exact
    if non_exact.any():
        distances_subset = np.maximum(distances[non_exact], np.finfo(float).eps)
        weights = 1.0 / np.power(distances_subset, power)
        neighbor_values = values[indices[non_exact]]
        grid_values[non_exact] = (weights * neighbor_values).sum(axis=1) / weights.sum(axis=1)

    grid_frame = mesh.grid_frame.copy()
    grid_frame["value"] = grid_values
    resolved_output = Path(output_path).resolve() if output_path is not None else None
    if resolved_output is not None:
        resolved_output.parent.mkdir(parents=True, exist_ok=True)
        grid_frame.to_csv(resolved_output, index=False, encoding="utf-8-sig")
    return GridResult(
        method="idw_interpolation",
        points_frame=dataset.points_frame.copy(),
        grid_frame=grid_frame,
        metadata={
            "grid_points_x": grid_points_x,
            "grid_points_y": grid_points_y,
            "power": power,
            "neighbors": neighbor_count,
        },
        output_path=resolved_output,
    )
