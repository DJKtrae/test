from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import pandas as pd

from plotting_functions.common.models import GridResult, PlotResult
from plotting_functions.plotting.level_style import (
    DEFAULT_FILL_COLORMAP,
    resolve_level_result,
)
from plotting_functions.plotting.plot_contour_map import plot_contour_map


def plot_contour_values_csv(
    grid_csv: str | Path,
    output_png: str | Path,
    *,
    x_col: str = "x",
    y_col: str = "y",
    value_col: str = "value",
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    colorbar_label: str | None = None,
    fill_level_method: str = "cumulative_freq",
    fill_level_count: int = 15,
    fill_level_values: Sequence[float] | None = None,
    fill_colormap: str = DEFAULT_FILL_COLORMAP,
    fill_colors: Sequence[str] | None = None,
    contour_line_values: Sequence[float] | None = None,
    contour_highlight_values: Sequence[float] | None = None,
    contour_line_color: str = "black",
    contour_line_width: float = 0.6,
    contour_highlight_width: float | None = None,
    contour_label_fmt: str | None = None,
    contour_label_fontsize: float | None = None,
    figsize: Sequence[float] | None = None,
    dpi: int = 300,
    image_formats: Sequence[str] | None = None,
    map_frame: dict[str, Any] | None = None,
    coordinate_grid: dict[str, Any] | None = None,
    scale_bar: dict[str, Any] | None = None,
    north_arrow: dict[str, Any] | None = None,
    map_notes: dict[str, Any] | Sequence[str] | str | None = None,
    legend_options: dict[str, Any] | None = None,
    colorbar_options: dict[str, Any] | None = None,
    text_options: dict[str, Any] | None = None,
) -> PlotResult:
    csv_path = Path(grid_csv).resolve()
    frame = pd.read_csv(csv_path, encoding="utf-8-sig")
    for column in (x_col, y_col, value_col):
        if column not in frame.columns:
            raise ValueError(f"Missing required column '{column}' in {csv_path}. Available: {list(frame.columns)}")

    grid_frame = pd.DataFrame(
        {
            "x": pd.to_numeric(frame[x_col], errors="coerce"),
            "y": pd.to_numeric(frame[y_col], errors="coerce"),
            "value": pd.to_numeric(frame[value_col], errors="coerce"),
        }
    )
    grid_frame = grid_frame.dropna(subset=["x", "y", "value"])
    if grid_frame.empty:
        raise ValueError("No valid (x,y,value) rows after numeric conversion.")

    grid_shape = grid_frame["x"].nunique() * grid_frame["y"].nunique()
    if grid_shape > len(grid_frame) * 20:
        raise ValueError("Input points are not a regular grid; provide gridded data before contour plotting.")

    grid_result = GridResult(
        method="grid_csv",
        points_frame=grid_frame.copy(),
        grid_frame=grid_frame,
        metadata={"input_csv": str(csv_path), "x_col": x_col, "y_col": y_col, "value_col": value_col},
    )

    level_result = resolve_level_result(
        grid_result,
        fill_level_method=fill_level_method,
        fill_level_count=int(fill_level_count),
        fill_level_values=fill_level_values,
    )

    return plot_contour_map(
        grid_result,
        output_png,
        level_result=level_result,
        title=title,
        level_count=int(fill_level_count),
        fill_colormap=fill_colormap,
        fill_colors=fill_colors,
        contour_line_values=contour_line_values,
        contour_highlight_values=contour_highlight_values,
        contour_line_color=contour_line_color,
        contour_line_width=float(contour_line_width),
        contour_highlight_width=contour_highlight_width,
        contour_label_fmt=contour_label_fmt,
        contour_label_fontsize=contour_label_fontsize,
        figsize=figsize,
        dpi=dpi,
        image_formats=image_formats,
        map_frame=map_frame,
        coordinate_grid=coordinate_grid,
        scale_bar=scale_bar,
        north_arrow=north_arrow,
        map_notes=map_notes,
        legend_options=legend_options,
        colorbar_options=colorbar_options,
        text_options=text_options,
        xlabel=xlabel or x_col,
        ylabel=ylabel or y_col,
        colorbar_label=colorbar_label or value_col,
    )
