from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import matplotlib.pyplot as plt
import numpy as np

from plotting_functions.common.models import GridResult, LevelResult, PlotResult
from plotting_functions.exporting import export_figure
from plotting_functions.plotting.level_style import (
    DEFAULT_FILL_COLORMAP,
    build_fill_style,
    extract_level_boundaries,
    resolve_level_result,
)
from plotting_functions.plotting.map_layout import (
    add_colorbar,
    add_dynamic_legend,
    apply_axis_tick_text_style,
    apply_final_map_elements,
    apply_map_frame,
    apply_plain_axis_numbers,
    apply_text_font_defaults,
    get_text_fontsize,
    ensure_chinese_font,
    is_enabled,
    pair_option,
    text_kwargs,
)


def _remove_filled_contour_edges(contour_set) -> None:
    collections = getattr(contour_set, "collections", None)
    if collections is not None:
        for collection in collections:
            collection.set_edgecolor("face")
            collection.set_linewidth(0.0)


def plot_contour_map(
    grid_result: GridResult,
    output_path: str | Path,
    *,
    level_result: LevelResult | None = None,
    title: str | None = None,
    level_count: int = 15,
    contour_line_values: Sequence[float] | None = None,
    contour_highlight_values: Sequence[float] | None = None,
    contour_line_color: str = "black",
    contour_line_width: float = 0.6,
    contour_highlight_width: float | None = None,
    contour_label_fmt: str | None = None,
    contour_label_fontsize: float | None = None,
    xlabel: str = "X",
    ylabel: str = "Y",
    colorbar_label: str = "value",
    fill_colormap: str = DEFAULT_FILL_COLORMAP,
    fill_colors: Sequence[str] | None = None,
    figsize: Sequence[float] | None = None,
    dpi: int = 300,
    map_frame: dict[str, Any] | None = None,
    coordinate_grid: dict[str, Any] | None = None,
    scale_bar: dict[str, Any] | None = None,
    north_arrow: dict[str, Any] | None = None,
    map_notes: dict[str, Any] | Sequence[str] | str | None = None,
    legend_options: dict[str, Any] | None = None,
    colorbar_options: dict[str, Any] | None = None,
    text_options: dict[str, Any] | None = None,
    image_formats: Sequence[str] | None = None,
) -> PlotResult:
    output_path = Path(output_path).resolve()
    grid_frame = grid_result.grid_frame.dropna(subset=["x", "y", "value"]).copy()
    pivot = grid_frame.pivot(index="x", columns="y", values="value").sort_index(axis=0).sort_index(axis=1)
    grid_x = np.repeat(pivot.index.to_numpy(dtype=float)[:, None], len(pivot.columns), axis=1)
    grid_y = np.repeat(pivot.columns.to_numpy(dtype=float)[None, :], len(pivot.index), axis=0)
    grid_z = pivot.to_numpy(dtype=float)

    if level_result is None:
        level_result = resolve_level_result(grid_result, fill_level_count=level_count)

    fill_levels = extract_level_boundaries(level_result)

    contour_line_source = "fill_levels"

    def _normalize_levels(values: Sequence[float] | None) -> np.ndarray | None:
        if values is None:
            return None
        normalized = np.unique(np.asarray([float(value) for value in values], dtype=float))
        return normalized if normalized.size > 0 else None

    major_levels = _normalize_levels(contour_line_values)
    highlight_levels = _normalize_levels(contour_highlight_values)
    default_contour_levels = fill_levels if fill_levels is not None else None

    base_contour_levels = None
    emphasized_contour_levels = None
    if major_levels is not None:
        emphasized_contour_levels = major_levels
        contour_line_source = "manual"
    else:
        base_contour_levels = default_contour_levels
        if default_contour_levels is None:
            contour_line_source = "default"
        if highlight_levels is not None:
            emphasized_contour_levels = highlight_levels
            if contour_line_source == "fill_levels":
                contour_line_source = "fill_levels_with_highlight"

    base_line_width = float(contour_line_width)
    major_line_width = float(contour_highlight_width) if contour_highlight_width is not None else float(contour_line_width)
    fill_style_source = "custom_colors" if fill_colors is not None else "colormap"

    apply_text_font_defaults(text_options)
    fig_size = pair_option(figsize, (11.0, 8.0))
    fig, ax = plt.subplots(figsize=fig_size)
    cmap, norm = build_fill_style(boundaries=fill_levels, cmap_name=fill_colormap, fill_colors=fill_colors)
    if fill_levels is not None:
        filled = ax.contourf(grid_x, grid_y, grid_z, levels=fill_levels, cmap=cmap, norm=norm, antialiased=False)
        _remove_filled_contour_edges(filled)
        add_colorbar(fig, ax, filled, boundaries=fill_levels, label=colorbar_label, options=colorbar_options, text_options=text_options)
    else:
        filled = ax.contourf(grid_x, grid_y, grid_z, levels=12, cmap=cmap, antialiased=False)
        _remove_filled_contour_edges(filled)
        add_colorbar(fig, ax, filled, label=colorbar_label, options=colorbar_options, text_options=text_options)

    labeled_contour_set = None
    if base_contour_levels is not None:
        base_contour_set = ax.contour(
            grid_x,
            grid_y,
            grid_z,
            levels=base_contour_levels,
            colors=contour_line_color,
            linewidths=base_line_width,
            linestyles="solid",
        )
        labeled_contour_set = base_contour_set
    if emphasized_contour_levels is not None:
        emphasized_contour_set = ax.contour(
            grid_x,
            grid_y,
            grid_z,
            levels=emphasized_contour_levels,
            colors=contour_line_color,
            linewidths=major_line_width,
            linestyles="solid",
        )
        labeled_contour_set = emphasized_contour_set
    if labeled_contour_set is None:
        labeled_contour_set = ax.contour(
            grid_x,
            grid_y,
            grid_z,
            levels=12,
            colors=contour_line_color,
            linewidths=base_line_width,
            linestyles="solid",
        )
    if contour_label_fmt is not None:
        ax.clabel(
            labeled_contour_set,
            inline=True,
            fmt=contour_label_fmt,
            fontsize=get_text_fontsize(text_options, "contour_label", contour_label_fontsize or 8),
        )
    ax.set_title(title or "Contour Map", **text_kwargs(text_options, "title"))
    ax.set_xlabel(xlabel, **text_kwargs(text_options, "axis_label"))
    ax.set_ylabel(ylabel, **text_kwargs(text_options, "axis_label"))
    apply_axis_tick_text_style(ax, text_options)
    ax.set_aspect("equal", adjustable="box")
    apply_plain_axis_numbers(ax)
    apply_final_map_elements(
        ax,
        map_frame=map_frame,
        coordinate_grid=coordinate_grid,
        scale_bar=scale_bar,
        north_arrow=north_arrow,
        map_notes=map_notes,
        text_options=text_options,
    )
    add_dynamic_legend(
        ax,
        legend_options,
        has_base=base_contour_levels is not None,
        has_major=major_levels is not None,
        has_highlight=highlight_levels is not None,
        line_color=contour_line_color,
        base_width=base_line_width,
        major_width=major_line_width,
        text_options=text_options,
    )
    fig.tight_layout()
    export_result = export_figure(fig, output_path, formats=image_formats, dpi=int(dpi), bbox_inches="tight")
    plt.close(fig)
    return PlotResult(
        task_name="plot_contour_map",
        image_path=export_result.primary_path,
        metadata={
            "grid_rows": int(len(grid_frame)),
            "level_method": level_result.method,
            "level_count": int(level_result.metadata.get("level_count", max(len(fill_levels) - 1, 0) if fill_levels is not None else 0)),
            "boundary_count": int(len(fill_levels)) if fill_levels is not None else 0,
            "contour_line_count": int(len(emphasized_contour_levels)) if emphasized_contour_levels is not None else int(len(base_contour_levels)) if base_contour_levels is not None else 0,
            "contour_major_count": int(len(emphasized_contour_levels)) if emphasized_contour_levels is not None else 0,
            "contour_line_source": contour_line_source,
            "fill_colormap": "custom" if fill_colors is not None else fill_colormap,
            "fill_color_count": int(len(fill_colors)) if fill_colors is not None else 0,
            "fill_style_source": fill_style_source,
            "figsize": list(fig_size),
            "dpi": int(dpi),
            "image_formats": list(export_result.paths.keys()),
            "image_paths": {image_format: str(path) for image_format, path in export_result.paths.items()},
            "map_frame": is_enabled(map_frame, default=False),
            "coordinate_grid": is_enabled(coordinate_grid, default=False),
            "scale_bar": is_enabled(scale_bar, default=False),
            "north_arrow": is_enabled(north_arrow, default=False),
            "legend": is_enabled(legend_options, default=False),
        },
    )
