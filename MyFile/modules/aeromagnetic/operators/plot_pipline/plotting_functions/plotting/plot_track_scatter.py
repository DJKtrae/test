from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import matplotlib.pyplot as plt

from plotting_functions.common.models import LoadedDataset, PlotResult
from plotting_functions.exporting import export_figure
from plotting_functions.plotting.map_layout import (
    apply_axis_tick_text_style,
    apply_final_map_elements,
    apply_plain_axis_numbers,
    apply_text_font_defaults,
    is_enabled,
    text_kwargs,
)


def plot_track_scatter(
    dataset: LoadedDataset,
    output_path: str | Path,
    *,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] = (10.0, 8.0),
    dpi: int = 300,
    point_size: float = 4.0,
    color: str = "#333333",
    marker: str = "o",
    alpha: float = 0.7,
    show_grid: bool = False,
    equal_aspect: bool = True,
    font_size: float | None = None,
    map_frame: dict[str, Any] | None = None,
    coordinate_grid: dict[str, Any] | None = None,
    scale_bar: dict[str, Any] | None = None,
    north_arrow: dict[str, Any] | None = None,
    map_notes: dict[str, Any] | Sequence[str] | str | None = None,
    text_options: dict[str, Any] | None = None,
    image_formats: Sequence[str] | None = None,
) -> PlotResult:
    if font_size and not text_options:
        text_options = {"title": {"fontsize": font_size + 2}, "axis_label": {"fontsize": font_size}, "tick": {"fontsize": font_size - 1}}
    apply_text_font_defaults(text_options)
    fig, ax = plt.subplots(figsize=figsize)

    ax.scatter(
        dataset.points_frame["x"],
        dataset.points_frame["y"],
        s=float(point_size),
        c=color,
        marker=marker,
        alpha=max(0.0, min(float(alpha), 1.0)),
        linewidths=0,
    )

    _title = title or f"Track Scatter - {dataset.value_field}"
    ax.set_title(_title, **text_kwargs(text_options, "title"))
    ax.set_xlabel(xlabel or dataset.x_field, **text_kwargs(text_options, "axis_label"))
    ax.set_ylabel(ylabel or dataset.y_field, **text_kwargs(text_options, "axis_label"))
    apply_axis_tick_text_style(ax, text_options)

    apply_plain_axis_numbers(ax)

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
        task_name="plot_track_scatter",
        image_path=export_result.primary_path,
        metadata={
            "rows": int(len(dataset.points_frame)),
            "point_size": float(point_size),
            "image_formats": list(export_result.paths.keys()),
            "image_paths": {image_format: str(path) for image_format, path in export_result.paths.items()},
            "map_frame": is_enabled(map_frame, default=False),
            "coordinate_grid": is_enabled(coordinate_grid, default=False),
            "scale_bar": is_enabled(scale_bar, default=False),
            "north_arrow": is_enabled(north_arrow, default=False),
            "map_notes": is_enabled(map_notes if isinstance(map_notes, dict) else {"enabled": bool(map_notes)}, default=False),
            "text": {
                "title_fontsize": text_kwargs(text_options, "title").get("fontsize"),
                "axis_label_fontsize": text_kwargs(text_options, "axis_label").get("fontsize"),
                "tick_fontsize": text_kwargs(text_options, "tick").get("fontsize"),
                "scale_bar_fontsize": text_kwargs(text_options, "scale_bar").get("fontsize"),
                "north_arrow_fontsize": text_kwargs(text_options, "north_arrow").get("fontsize"),
                "notes_fontsize": text_kwargs(text_options, "notes").get("fontsize"),
            },
            "scale_bar_style": {
                "length": scale_bar.get("length") if isinstance(scale_bar, dict) else None,
                "linewidth": scale_bar.get("linewidth") if isinstance(scale_bar, dict) else None,
                "tick_linewidth": scale_bar.get("tick_linewidth") if isinstance(scale_bar, dict) else None,
                "tick_height_fraction": scale_bar.get("tick_height_fraction") if isinstance(scale_bar, dict) else None,
            },
        },
    )
