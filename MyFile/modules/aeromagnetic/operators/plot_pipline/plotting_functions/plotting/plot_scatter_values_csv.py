from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize

from plotting_functions.common.models import PlotResult
from plotting_functions.exporting.figure_export import export_figure
from plotting_functions.plotting.map_layout import (
    apply_axis_tick_text_style,
    apply_colorbar_text_style,
    apply_final_map_elements,
    apply_plain_axis_numbers,
    apply_text_font_defaults,
    is_enabled,
    text_kwargs,
)


def plot_scatter_values_csv(
    values_csv: str | Path,
    output_png: str | Path,
    *,
    x_col: str = "x",
    y_col: str = "y",
    value_col: str = "value",
    value_mapping: str = "color",
    title: str | None = None,
    figsize: tuple[float, float] = (10.0, 8.0),
    dpi: int = 300,
    cmap: str = "viridis",
    marker: str = "o",
    point_size: float = 24.0,
    alpha: float = 0.9,
    vmin: float | None = None,
    vmax: float | None = None,
    clip_quantiles: tuple[float, float] | None = (0.01, 0.99),
    show_grid: bool = True,
    equal_aspect: bool = True,
    xlabel: str | None = None,
    ylabel: str | None = None,
    colorbar_label: str | None = None,
    font_size: float | None = None,
    title_font_size: float | None = None,
    axis_label_font_size: float | None = None,
    tick_font_size: float | None = None,
    colorbar_font_size: float | None = None,
    map_frame: dict[str, Any] | None = None,
    coordinate_grid: dict[str, Any] | None = None,
    scale_bar: dict[str, Any] | None = None,
    north_arrow: dict[str, Any] | None = None,
    map_notes: dict[str, Any] | list[str] | tuple[str, ...] | str | None = None,
    text_options: dict[str, Any] | None = None,
    show: bool = False,
    image_formats: tuple[str, ...] | list[str] | None = None,
) -> PlotResult:
    csv_path = Path(values_csv).resolve()
    out_path = Path(output_png).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    frame = pd.read_csv(csv_path, encoding="utf-8-sig")
    for col in (x_col, y_col, value_col):
        if col not in frame.columns:
            raise ValueError(f"Missing required column '{col}' in {csv_path}. Available: {list(frame.columns)}")
    x = pd.to_numeric(frame[x_col], errors="coerce")
    y = pd.to_numeric(frame[y_col], errors="coerce")
    v = pd.to_numeric(frame[value_col], errors="coerce")
    valid = x.notna() & y.notna() & v.notna()
    x = x[valid].to_numpy(dtype=float)
    y = y[valid].to_numpy(dtype=float)
    v = v[valid].to_numpy(dtype=float)
    if x.size == 0:
        raise ValueError("No valid (x,y,value) rows after numeric conversion.")

    resolved_vmin = float(vmin) if vmin is not None else float(np.nanmin(v))
    resolved_vmax = float(vmax) if vmax is not None else float(np.nanmax(v))
    if clip_quantiles is not None and vmin is None and vmax is None:
        low_q, high_q = clip_quantiles
        qmin, qmax = np.quantile(v, [low_q, high_q])
        if np.isfinite(qmin) and np.isfinite(qmax) and qmin < qmax:
            resolved_vmin = float(qmin)
            resolved_vmax = float(qmax)
    if np.isclose(resolved_vmin, resolved_vmax):
        resolved_vmin -= 1.0
        resolved_vmax += 1.0

    if text_options is None and any(value is not None for value in (font_size, title_font_size, axis_label_font_size, tick_font_size, colorbar_font_size)):
        base_font = float(font_size or 10.0)
        text_options = {
            "title": {"fontsize": title_font_size or base_font + 2},
            "axis_label": {"fontsize": axis_label_font_size or base_font},
            "tick": {"fontsize": tick_font_size or base_font - 1},
            "colorbar_label": {"fontsize": colorbar_font_size or base_font - 1},
            "colorbar_tick": {"fontsize": colorbar_font_size or base_font - 1},
        }
    apply_text_font_defaults(text_options)

    fig, ax = plt.subplots(figsize=figsize)

    mapping = str(value_mapping).strip().lower()
    if mapping == "size":
        size_norm = Normalize(vmin=resolved_vmin, vmax=resolved_vmax)
        sizes = size_norm(v) * float(point_size) + 1.0
        artist = ax.scatter(
            x, y,
            s=sizes,
            c=v,
            cmap=cmap,
            norm=Normalize(vmin=resolved_vmin, vmax=resolved_vmax),
            marker=marker,
            alpha=max(0.0, min(float(alpha), 1.0)),
            linewidths=0,
        )
    else:
        artist = ax.scatter(
            x, y,
            c=v,
            s=float(point_size),
            cmap=cmap,
            norm=Normalize(vmin=resolved_vmin, vmax=resolved_vmax),
            marker=marker,
            alpha=max(0.0, min(float(alpha), 1.0)),
            linewidths=0,
        )

    ax.set_title(title or "Scatter", **text_kwargs(text_options, "title"))
    ax.set_xlabel(xlabel or x_col, **text_kwargs(text_options, "axis_label"))
    ax.set_ylabel(ylabel or y_col, **text_kwargs(text_options, "axis_label"))
    cbar = fig.colorbar(artist, ax=ax, label=colorbar_label or value_col)
    apply_colorbar_text_style(cbar, text_options)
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
    export_result = export_figure(fig, out_path, formats=image_formats, dpi=int(dpi), bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close(fig)

    return PlotResult(
        task_name="plot_scatter_values_csv",
        image_path=export_result.primary_path,
        metadata={
            "input_csv": str(csv_path),
            "x_col": x_col,
            "y_col": y_col,
            "value_col": value_col,
            "value_mapping": mapping,
            "rows": int(x.size),
            "vmin": resolved_vmin,
            "vmax": resolved_vmax,
            "cmap": cmap,
            "image_outputs": {image_format: str(path) for image_format, path in export_result.paths.items()},
            "map_frame": is_enabled(map_frame, default=False),
            "coordinate_grid": is_enabled(coordinate_grid, default=False),
            "scale_bar": is_enabled(scale_bar, default=False),
            "north_arrow": is_enabled(north_arrow, default=False),
            "map_notes": is_enabled(map_notes if isinstance(map_notes, dict) else {"enabled": bool(map_notes)}, default=False),
        },
    )
