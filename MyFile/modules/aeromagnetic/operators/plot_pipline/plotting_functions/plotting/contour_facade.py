from __future__ import annotations

from pathlib import Path
from typing import Any

from plotting_functions.common.models import GridResult, PlotResult
from plotting_functions.plotting.level_style import resolve_level_result
from plotting_functions.plotting.plot_contour_map import plot_contour_map
from plotting_functions.plotting.plot_contour_values_csv import plot_contour_values_csv


def render_contour_figure_from_grid_csv(
    grid_csv: str | Path,
    output_path: str | Path,
    **plot_kwargs: Any,
) -> PlotResult:
    return plot_contour_values_csv(grid_csv, output_path, **plot_kwargs)


def render_contour_figure_from_grid_result(
    grid_result: GridResult,
    output_path: str | Path,
    **plot_kwargs: Any,
) -> PlotResult:
    level_result = plot_kwargs.pop("level_result", None)
    fill_level_method = plot_kwargs.pop("fill_level_method", "cumulative_freq")
    fill_level_count = int(plot_kwargs.pop("fill_level_count", 15))
    fill_level_values = plot_kwargs.pop("fill_level_values", None)
    if level_result is None:
        level_result = resolve_level_result(
            grid_result,
            fill_level_method=str(fill_level_method),
            fill_level_count=fill_level_count,
            fill_level_values=fill_level_values,
        )
    return plot_contour_map(grid_result, output_path, level_result=level_result, **plot_kwargs)
