from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from plotting_functions.common.io import load_dataset_from_file
from plotting_functions.common.models import PlotResult
from plotting_functions.plotting.plot_original_sample_scatter import plot_original_sample_scatter
from plotting_functions.plotting.plot_track_scatter import plot_track_scatter


def render_sample_scatter_figure_from_extracted_values(
    input_path: str | Path,
    output_path: str | Path,
    *,
    x_field: str = "x",
    y_field: str = "y",
    value_field: str = "value",
    coordinate_mode: str = "custom",
    excel_sheet: str | int | None = 0,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    dpi: int = 300,
    marker: str = "o",
    point_size: float = 24.0,
    alpha: float = 0.9,
    level_count: int = 15,
    fill_colormap: str = "viridis",
    fill_colors: Sequence[str] | None = None,
    show_grid: bool = False,
    equal_aspect: bool = True,
    font_size: float | None = None,
    map_elements: dict[str, Any] | None = None,
    text_options: dict[str, Any] | None = None,
    image_formats: Sequence[str] | None = None,
) -> PlotResult:
    dataset = load_dataset_from_file(
        input_path,
        value_field=value_field,
        x_field=x_field,
        y_field=y_field,
        excel_sheet=excel_sheet,
        coordinate_mode=coordinate_mode,
    )
    return plot_original_sample_scatter(
        dataset,
        output_path,
        level_count=level_count,
        fill_colormap=fill_colormap,
        fill_colors=fill_colors,
        title=title,
        xlabel=xlabel,
        ylabel=ylabel,
        figsize=figsize or (10.0, 8.0),
        dpi=dpi,
        marker=marker,
        point_size=point_size,
        alpha=alpha,
        show_grid=show_grid,
        equal_aspect=equal_aspect,
        font_size=font_size,
        map_frame=(map_elements or {}).get("frame"),
        coordinate_grid=(map_elements or {}).get("coordinate_grid"),
        scale_bar=(map_elements or {}).get("scale_bar"),
        north_arrow=(map_elements or {}).get("north_arrow"),
        map_notes=(map_elements or {}).get("notes"),
        text_options=text_options,
        image_formats=image_formats,
    )


def render_track_scatter_figure_from_standardized_data(
    input_path: str | Path,
    output_path: str | Path,
    *,
    x_field: str = "x_coord",
    y_field: str = "y_coord",
    value_field: str = "value",
    coordinate_mode: str = "projected",
    excel_sheet: str | int | None = 0,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    dpi: int = 300,
    point_size: float = 4.0,
    color: str = "#333333",
    marker: str = "o",
    alpha: float = 0.7,
    show_grid: bool = False,
    equal_aspect: bool = True,
    font_size: float | None = None,
    map_elements: dict[str, Any] | None = None,
    text_options: dict[str, Any] | None = None,
    image_formats: Sequence[str] | None = None,
) -> PlotResult:
    dataset = load_dataset_from_file(
        input_path,
        value_field=value_field,
        x_field=x_field,
        y_field=y_field,
        excel_sheet=excel_sheet,
        coordinate_mode=coordinate_mode,
    )
    return plot_track_scatter(
        dataset,
        output_path,
        title=title,
        xlabel=xlabel,
        ylabel=ylabel,
        figsize=figsize or (10.0, 8.0),
        dpi=dpi,
        point_size=point_size,
        color=color,
        marker=marker,
        alpha=alpha,
        show_grid=show_grid,
        equal_aspect=equal_aspect,
        font_size=font_size,
        map_frame=(map_elements or {}).get("frame"),
        coordinate_grid=(map_elements or {}).get("coordinate_grid"),
        scale_bar=(map_elements or {}).get("scale_bar"),
        north_arrow=(map_elements or {}).get("north_arrow"),
        map_notes=(map_elements or {}).get("notes"),
        text_options=text_options,
        image_formats=image_formats,
    )
