from __future__ import annotations

from pathlib import Path
from typing import Sequence

import matplotlib.pyplot as plt

from plotting_functions.common.models import GridResult, LevelResult, LoadedDataset, PlotResult
from plotting_functions.exporting import export_figure
from plotting_functions.plotting.map_layout import (
    apply_axis_tick_text_style,
    apply_colorbar_text_style,
    apply_final_map_elements,
    apply_plain_axis_numbers,
    apply_text_font_defaults,
    is_enabled,
    text_kwargs,
)
from plotting_functions.plotting.level_style import (
    DEFAULT_FILL_COLORMAP,
    build_fill_style,
    extract_level_boundaries,
    resolve_level_result,
)


def plot_original_sample_scatter(
    dataset: LoadedDataset,
    output_path: str | Path,
    *,
    level_result: LevelResult | None = None,
    level_count: int = 15,
    fill_colormap: str = DEFAULT_FILL_COLORMAP,
    fill_colors: Sequence[str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] = (10.0, 8.0),
    dpi: int = 300,
    marker: str = "o",
    point_size: float = 24.0,
    alpha: float = 0.9,
    show_grid: bool = False,
    equal_aspect: bool = True,
    font_size: float | None = None,
    map_frame: dict | None = None,
    coordinate_grid: dict | None = None,
    scale_bar: dict | None = None,
    north_arrow: dict | None = None,
    map_notes: dict | Sequence[str] | str | None = None,
    text_options: dict | None = None,
    image_formats: Sequence[str] | None = None,
) -> PlotResult:
    points_frame = dataset.points_frame.dropna(subset=["x", "y", "value"]).copy()
    if level_result is None:
        grid_result = GridResult(
            method="sample_points",
            points_frame=points_frame,
            grid_frame=points_frame[["x", "y", "value"]].copy(),
        )
        level_result = resolve_level_result(grid_result, fill_level_count=level_count)

    boundaries = extract_level_boundaries(level_result)
    fill_style_source = "custom_colors" if fill_colors is not None else "colormap"

    if text_options is None and font_size is not None:
        base_font = float(font_size or 10.0)
        text_options = {
            "title": {"fontsize": base_font + 2},
            "axis_label": {"fontsize": base_font},
            "tick": {"fontsize": base_font - 1},
            "colorbar_label": {"fontsize": base_font - 1},
            "colorbar_tick": {"fontsize": base_font - 1},
        }
    apply_text_font_defaults(text_options)

    fig, ax = plt.subplots(figsize=figsize)
    cmap, norm = build_fill_style(boundaries=boundaries, cmap_name=fill_colormap, fill_colors=fill_colors)

    if boundaries is not None:
        artist = ax.scatter(
            points_frame["x"],
            points_frame["y"],
            c=points_frame["value"],
            s=float(point_size),
            cmap=cmap,
            norm=norm,
            marker=marker,
            alpha=max(0.0, min(float(alpha), 1.0)),
            linewidths=0,
        )
        cbar = fig.colorbar(artist, ax=ax, boundaries=boundaries, spacing="uniform", label=dataset.value_field)
    else:
        artist = ax.scatter(
            points_frame["x"],
            points_frame["y"],
            c=points_frame["value"],
            s=float(point_size),
            cmap=cmap,
            marker=marker,
            alpha=max(0.0, min(float(alpha), 1.0)),
            linewidths=0,
        )
        cbar = fig.colorbar(artist, ax=ax, label=dataset.value_field)

    _title = title or f"Original Sample Scatter - {dataset.value_field}"
    ax.set_title(_title, **text_kwargs(text_options, "title"))
    ax.set_xlabel(xlabel or dataset.x_field, **text_kwargs(text_options, "axis_label"))
    ax.set_ylabel(ylabel or dataset.y_field, **text_kwargs(text_options, "axis_label"))
    apply_axis_tick_text_style(ax, text_options)

    apply_plain_axis_numbers(ax)
    apply_colorbar_text_style(cbar, text_options)

    if equal_aspect:
        ax.set_aspect("equal", adjustable="box")
    if show_grid:
        ax.grid(True, which="major", linestyle="--", linewidth=0.7, color="0.35", alpha=0.7)
    apply_final_map_elements(
        ax,
        map_frame=map_frame,
        coordinate_grid=coordinate_grid,
        scale_bar=scale_bar,
        north_arrow=north_arrow,
        map_notes=map_notes,
        text_options=text_options,
    )

    fig.tight_layout()
    export_result = export_figure(fig, output_path, formats=image_formats, dpi=int(dpi), bbox_inches="tight")
    plt.close(fig)

    return PlotResult(
        task_name="plot_original_sample_scatter",
        image_path=export_result.primary_path,
        metadata={
            "rows": int(len(points_frame)),
            "level_method": level_result.method,
            "level_count": int(level_result.metadata.get("level_count", max(len(boundaries) - 1, 0) if boundaries is not None else 0)),
            "boundary_count": int(len(boundaries)) if boundaries is not None else 0,
            "fill_colormap": "custom" if fill_colors is not None else fill_colormap,
            "fill_color_count": int(len(fill_colors)) if fill_colors is not None else 0,
            "fill_style_source": fill_style_source,
            "image_formats": list(export_result.paths.keys()),
            "image_paths": {image_format: str(path) for image_format, path in export_result.paths.items()},
            "map_frame": is_enabled(map_frame, default=False),
            "coordinate_grid": is_enabled(coordinate_grid, default=False),
            "scale_bar": is_enabled(scale_bar, default=False),
            "north_arrow": is_enabled(north_arrow, default=False),
            "map_notes": is_enabled(map_notes if isinstance(map_notes, dict) else {"enabled": bool(map_notes)}, default=False),
        },
    )
