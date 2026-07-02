from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from plotting_functions.common.models import PlotResult
from plotting_functions.exporting.figure_export import export_figure
from plotting_functions.plotting.map_layout import (
    apply_axis_tick_text_style,
    apply_plain_axis_numbers,
    apply_text_font_defaults,
    get_text_font_family,
    get_text_fontsize,
    text_kwargs,
)


def plot_line_csv(
    values_csv: str | Path,
    output_png: str | Path,
    *,
    x_col: str | None = None,
    y_col: str | None = None,
    y_cols: list[str] | tuple[str, ...] | None = None,
    group_col: str | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] = (10.0, 5.5),
    dpi: int = 300,
    line_style: str = "-",
    line_width: float = 1.8,
    line_color: str | None = None,
    colors: list[str] | tuple[str, ...] | None = None,
    marker: str | None = "o",
    marker_size: float = 3.5,
    markevery: int | None = None,
    alpha: float = 0.95,
    smooth: bool = False,
    smooth_points: int = 300,
    show_grid: bool = True,
    legend: dict[str, Any] | None = None,
    xlim: list[float] | tuple[float, float] | None = None,
    ylim: list[float] | tuple[float, float] | None = None,
    font_size: float | None = None,
    title_font_size: float | None = None,
    axis_label_font_size: float | None = None,
    tick_font_size: float | None = None,
    text_options: dict[str, Any] | None = None,
    show: bool = False,
    image_formats: tuple[str, ...] | list[str] | None = None,
    html_path: str | Path | None = None,
    html_options: dict[str, Any] | None = None,
) -> PlotResult:
    csv_path = Path(values_csv).resolve()
    out_path = Path(output_png).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    frame = pd.read_csv(csv_path, encoding="utf-8-sig")
    if frame.empty:
        raise ValueError(f"No rows found in {csv_path}")

    resolved_y_cols = _resolve_y_columns(frame, x_col=x_col, y_col=y_col, y_cols=y_cols, group_col=group_col)
    if x_col is not None and x_col not in frame.columns:
        raise ValueError(f"Missing x column '{x_col}' in {csv_path}. Available: {list(frame.columns)}")
    if group_col is not None and group_col not in frame.columns:
        raise ValueError(f"Missing group column '{group_col}' in {csv_path}. Available: {list(frame.columns)}")

    if text_options is None and any(value is not None for value in (font_size, title_font_size, axis_label_font_size, tick_font_size)):
        base_font = float(font_size or 10.0)
        text_options = {
            "title": {"fontsize": title_font_size or base_font + 2},
            "axis_label": {"fontsize": axis_label_font_size or base_font},
            "tick": {"fontsize": tick_font_size or base_font - 1},
        }
    apply_text_font_defaults(text_options)

    fig, ax = plt.subplots(figsize=figsize)
    legend_options = legend or {}
    legend_enabled = bool(legend_options.get("enabled", True))
    color_values = list(colors or [])
    html_series: list[dict[str, Any]] = []
    series_count = 0
    rows_plotted = 0

    if group_col:
        y_name = resolved_y_cols[0]
        for index, (group_value, group_frame) in enumerate(frame.groupby(group_col, sort=False)):
            color = _series_color(index, line_color=line_color, colors=color_values)
            plotted_rows = _plot_one_series(
                ax,
                group_frame,
                x_col=x_col,
                y_col=y_name,
                label=str(group_value),
                color=color,
                line_style=line_style,
                line_width=line_width,
                marker=marker,
                marker_size=marker_size,
                markevery=markevery,
                alpha=alpha,
                smooth=smooth,
                smooth_points=smooth_points,
                html_series=html_series,
            )
            if plotted_rows:
                series_count += 1
                rows_plotted += plotted_rows
    else:
        for index, y_name in enumerate(resolved_y_cols):
            color = _series_color(index, line_color=line_color, colors=color_values)
            plotted_rows = _plot_one_series(
                ax,
                frame,
                x_col=x_col,
                y_col=y_name,
                label=y_name,
                color=color,
                line_style=line_style,
                line_width=line_width,
                marker=marker,
                marker_size=marker_size,
                markevery=markevery,
                alpha=alpha,
                smooth=smooth,
                smooth_points=smooth_points,
                html_series=html_series,
            )
            if plotted_rows:
                series_count += 1
                rows_plotted += plotted_rows

    if series_count == 0:
        raise ValueError("No valid line series after numeric conversion.")

    ax.set_title(title or "Line Chart", **text_kwargs(text_options, "title"))
    ax.set_xlabel(xlabel or x_col or "index", **text_kwargs(text_options, "axis_label"))
    ax.set_ylabel(ylabel or (resolved_y_cols[0] if len(resolved_y_cols) == 1 else "value"), **text_kwargs(text_options, "axis_label"))
    apply_axis_tick_text_style(ax, text_options)

    apply_plain_axis_numbers(ax)

    if xlim is not None:
        ax.set_xlim(_pair(xlim, name="xlim"))
    if ylim is not None:
        ax.set_ylim(_pair(ylim, name="ylim"))
    if show_grid:
        ax.grid(True, which="major", linestyle="--", linewidth=0.7, color="0.35", alpha=0.55)
    if legend_enabled and series_count > 1:
        legend_artist = ax.legend(
            title=legend_options.get("title"),
            loc=legend_options.get("location", "best"),
            fontsize=get_text_fontsize(text_options, "legend", legend_options.get("fontsize")),
        )
        legend_family = get_text_font_family(text_options, "legend")
        if legend_family:
            for item in legend_artist.get_texts():
                item.set_fontfamily(legend_family)
            if legend_artist.get_title() is not None:
                legend_artist.get_title().set_fontfamily(legend_family)

    fig.tight_layout()
    export_result = export_figure(fig, out_path, formats=image_formats, dpi=int(dpi), bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close(fig)

    resolved_html_path: Path | None = None
    html_enabled = bool((html_options or {}).get("enabled", False)) or html_path is not None
    if html_enabled:
        resolved_html_path = Path(html_path).resolve() if html_path else export_result.primary_path.with_suffix(".html")
        _write_line_html(
            resolved_html_path,
            series=html_series,
            title=title or "Line Chart",
            xlabel=xlabel or x_col or "index",
            ylabel=ylabel or (resolved_y_cols[0] if len(resolved_y_cols) == 1 else "value"),
            text_options=text_options,
            options=html_options,
        )

    image_outputs = {image_format: str(path) for image_format, path in export_result.paths.items()}
    metadata: dict[str, Any] = {
        "input_csv": str(csv_path),
        "x_col": x_col,
        "y_cols": resolved_y_cols,
        "group_col": group_col,
        "series_count": int(series_count),
        "rows_plotted": int(rows_plotted),
        "smooth": bool(smooth),
        "image_outputs": image_outputs,
        "image_paths": image_outputs,
        "text": {
            "title_fontsize": get_text_fontsize(text_options, "title"),
            "axis_label_fontsize": get_text_fontsize(text_options, "axis_label"),
            "tick_fontsize": get_text_fontsize(text_options, "tick"),
            "legend_fontsize": get_text_fontsize(text_options, "legend", legend_options.get("fontsize")),
            "font_family": get_text_font_family(text_options),
        },
    }
    if resolved_html_path is not None:
        metadata["html_path"] = str(resolved_html_path)

    return PlotResult(
        task_name="plot_line_csv",
        image_path=export_result.primary_path,
        metadata=metadata,
    )


def _resolve_y_columns(
    frame: pd.DataFrame,
    *,
    x_col: str | None,
    y_col: str | None,
    y_cols: list[str] | tuple[str, ...] | None,
    group_col: str | None,
) -> list[str]:
    if y_cols:
        resolved = [str(value) for value in y_cols]
    elif y_col:
        resolved = [str(y_col)]
    else:
        excluded = {value for value in (x_col, group_col) if value}
        candidates = [str(column) for column in frame.columns if str(column) not in excluded]
        if not candidates:
            raise ValueError("No y column could be inferred from the CSV.")
        resolved = [candidates[-1]]

    missing = [column for column in resolved if column not in frame.columns]
    if missing:
        raise ValueError(f"Missing y column(s) {missing}. Available: {list(frame.columns)}")
    if group_col and len(resolved) != 1:
        raise ValueError("group_col mode supports exactly one y column. Use y_col, not y_cols.")
    return resolved


def _plot_one_series(
    ax,
    frame: pd.DataFrame,
    *,
    x_col: str | None,
    y_col: str,
    label: str,
    color: str | None,
    line_style: str,
    line_width: float,
    marker: str | None,
    marker_size: float,
    markevery: int | None,
    alpha: float,
    smooth: bool,
    smooth_points: int,
    html_series: list[dict[str, Any]] | None = None,
) -> int:
    x_values = pd.Series(np.arange(len(frame), dtype=float), index=frame.index) if x_col is None else pd.to_numeric(frame[x_col], errors="coerce")
    y_values = pd.to_numeric(frame[y_col], errors="coerce")
    valid = x_values.notna() & y_values.notna()
    x = x_values[valid].to_numpy(dtype=float)
    y = y_values[valid].to_numpy(dtype=float)
    if x.size == 0:
        return 0

    order = np.argsort(x)
    x = x[order]
    y = y[order]
    plot_x, plot_y = _smooth_xy(x, y, enabled=smooth, points=smooth_points)
    resolved_markevery = markevery
    if smooth and marker and resolved_markevery is None:
        resolved_markevery = max(1, int(len(plot_x) / 20))

    ax.plot(
        plot_x,
        plot_y,
        label=label,
        color=color,
        linestyle=line_style,
        linewidth=float(line_width),
        marker=_normalize_marker(marker),
        markersize=float(marker_size),
        markevery=resolved_markevery,
        alpha=max(0.0, min(float(alpha), 1.0)),
    )
    if html_series is not None:
        html_series.append(
            {
                "label": label,
                "x": np.round(plot_x, 6).tolist(),
                "y": np.round(plot_y, 6).tolist(),
                "color": color,
                "line_width": float(line_width),
                "line_style": line_style,
                "marker": _normalize_marker(marker),
                "marker_size": float(marker_size),
                "alpha": max(0.0, min(float(alpha), 1.0)),
            }
        )
    return int(x.size)


def _smooth_xy(x: np.ndarray, y: np.ndarray, *, enabled: bool, points: int) -> tuple[np.ndarray, np.ndarray]:
    if not enabled or x.size < 4:
        return x, y

    unique_x, inverse = np.unique(x, return_inverse=True)
    if unique_x.size < 4:
        return x, y

    unique_y = np.zeros(unique_x.shape, dtype=float)
    for index in range(unique_x.size):
        unique_y[index] = float(np.mean(y[inverse == index]))

    dense_x = np.linspace(float(unique_x.min()), float(unique_x.max()), max(int(points), unique_x.size))
    try:
        from scipy.interpolate import make_interp_spline

        spline = make_interp_spline(unique_x, unique_y, k=min(3, unique_x.size - 1))
        dense_y = spline(dense_x)
    except Exception:
        dense_y = np.interp(dense_x, unique_x, unique_y)
    return dense_x, dense_y


def _series_color(index: int, *, line_color: str | None, colors: list[str]) -> str | None:
    if colors:
        return colors[index % len(colors)]
    if line_color and index == 0:
        return line_color
    return None


def _normalize_marker(marker: str | None) -> str | None:
    if marker is None:
        return None
    text = str(marker).strip()
    if not text or text.lower() in {"none", "null", "false"}:
        return None
    return text


def _pair(value: list[float] | tuple[float, float], *, name: str) -> tuple[float, float]:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (float(value[0]), float(value[1]))
    raise ValueError(f"{name} must be a 2-item list/tuple")


def _write_line_html(
    path: Path,
    *,
    series: list[dict[str, Any]],
    title: str,
    xlabel: str,
    ylabel: str,
    text_options: dict[str, Any] | None,
    options: dict[str, Any] | None,
) -> None:
    opts = options or {}
    marker_enabled = bool(opts.get("markers", True))
    traces = []
    for item in series:
        marker = item.get("marker") if marker_enabled else None
        mode = "lines+markers" if marker else "lines"
        trace: dict[str, Any] = {
            "type": "scattergl",
            "mode": mode,
            "name": item["label"],
            "x": item["x"],
            "y": item["y"],
            "line": {"width": item["line_width"], "dash": _plotly_dash(item["line_style"])},
            "opacity": item["alpha"],
            "hovertemplate": (
                f"{html.escape(xlabel)}: %{{x}}<br>"
                f"{html.escape(ylabel)}: %{{y}}<br>"
                f"序列: {html.escape(str(item['label']))}<extra></extra>"
            ),
        }
        if item.get("color"):
            trace["line"]["color"] = item["color"]
        if marker:
            trace["marker"] = {"size": item["marker_size"]}
            if item.get("color"):
                trace["marker"]["color"] = item["color"]
        traces.append(trace)

    font_family = get_text_font_family(text_options) or "Noto Sans CJK SC, Microsoft YaHei, Arial, sans-serif"
    layout = {
        "title": {"text": title, "font": _plotly_font(text_options, "title", font_family)},
        "xaxis": {"title": {"text": xlabel, "font": _plotly_font(text_options, "axis_label", font_family)}},
        "yaxis": {"title": {"text": ylabel, "font": _plotly_font(text_options, "axis_label", font_family)}},
        "legend": {"font": _plotly_font(text_options, "legend", font_family), "title": {"text": str(opts.get("legend_title", ""))}},
        "hovermode": "closest",
        "template": "plotly_white",
        "margin": {"l": 70, "r": 30, "t": 70, "b": 60},
        "font": _plotly_font(text_options, "tick", font_family),
    }
    document = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)}</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    html, body, #plot {{ width: 100%; height: 100%; margin: 0; }}
    body {{ font-family: {html.escape(font_family)}; }}
  </style>
</head>
<body>
  <div id="plot"></div>
  <script>
    const traces = {json.dumps(traces, ensure_ascii=False)};
    const layout = {json.dumps(layout, ensure_ascii=False)};
    Plotly.newPlot("plot", traces, layout, {{responsive: true, displaylogo: false}});
  </script>
</body>
</html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")


def _plotly_dash(line_style: str) -> str:
    return {"--": "dash", ":": "dot", "-.": "dashdot"}.get(str(line_style), "solid")


def _plotly_font(text_options: dict[str, Any] | None, role: str, fallback_family: str) -> dict[str, Any]:
    font: dict[str, Any] = {"family": get_text_font_family(text_options, role) or fallback_family}
    fontsize = get_text_fontsize(text_options, role)
    if fontsize is not None:
        font["size"] = fontsize
    return font
