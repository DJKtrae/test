from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_job_json(path: str | Path) -> dict[str, Any]:
    file_path = Path(path).resolve()
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return json.loads(file_path.read_text(encoding=encoding))
        except Exception:
            continue
    return json.loads(file_path.read_text())


def _resolve_image_formats(outputs: dict[str, Any], options: dict[str, Any]) -> list[str] | None:
    unsupported_output_keys = sorted(set(outputs) & {"image_formats", "svg", "pdf", "jpg", "jpeg"})
    if unsupported_output_keys:
        raise ValueError(
            "Use job.outputs.png as the base image path and job.options.image_formats for image formats; "
            f"unsupported output keys: {unsupported_output_keys}"
        )
    formats = options.get("image_formats")
    if formats is None:
        return None
    if isinstance(formats, str):
        return [formats]
    return [str(value) for value in formats]


def _validate_common_plot_options(options: dict[str, Any], *, allow_map_elements: bool) -> None:
    legacy_text_keys = {
        "font_size",
        "title_font_size",
        "axis_label_font_size",
        "tick_font_size",
        "colorbar_font_size",
    }
    unsupported_text_keys = sorted(set(options) & legacy_text_keys)
    if unsupported_text_keys:
        raise ValueError(
            "Use job.options.text for all title, axis, tick, legend, and colorbar font settings; "
            f"unsupported option keys: {unsupported_text_keys}"
        )
    for name in ("text", "map_elements"):
        value = options.get(name)
        if value is not None and not isinstance(value, dict):
            raise ValueError(f"job.options.{name} must be an object")
    if not allow_map_elements and options.get("map_elements") is not None:
        raise ValueError("job.options.map_elements is only supported for map/scatter plots, not plot_line")
    map_elements = options.get("map_elements") or {}
    if isinstance(map_elements, dict):
        scale_bar = map_elements.get("scale_bar") or {}
        if isinstance(scale_bar, dict) and "height_fraction" in scale_bar:
            raise ValueError("Use job.options.map_elements.scale_bar.tick_height_fraction; unsupported scale_bar key: height_fraction")
    legend = options.get("legend") or {}
    if isinstance(legend, dict):
        unsupported_legend_text_keys = sorted(set(legend) & {"fontsize", "title_fontsize"})
        if unsupported_legend_text_keys:
            raise ValueError(
                "Use job.options.text.legend for legend font settings; "
                f"unsupported legend keys: {unsupported_legend_text_keys}"
            )
    elif legend:
        raise ValueError("job.options.legend must be an object")


def _result_outputs(result) -> dict[str, str]:
    image_paths = result.metadata.get("image_paths") or result.metadata.get("image_outputs")
    outputs = (
        {str(image_format): str(path) for image_format, path in image_paths.items()}
        if isinstance(image_paths, dict)
        else {str(result.image_path.suffix).lstrip(".").lower() or "png": str(result.image_path)}
    )
    if result.metadata.get("html_path"):
        outputs["html"] = str(result.metadata["html_path"])
    if result.metadata.get("summary_json_path"):
        outputs["summary_json"] = str(result.metadata["summary_json_path"])
    return outputs


def _resolve_output_path(outputs: dict[str, Any], image_formats: list[str] | None) -> Path:
    output_path = outputs.get("png")
    return _resolve_path(output_path, name="outputs.png")


def _resolve_path(value: str | Path | None, *, name: str) -> Path:
    if not value:
        raise ValueError(f"job.{name} is required")
    path = Path(value)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    return path


def run_plot_job(job: dict[str, Any]) -> dict[str, Any]:
    task = str(job.get("task") or "").strip()
    if task not in {
        "plot_multi_batch_scatter",
        "plot_scatter_values",
        "plot_line",
        "plot_contour_map",
        "plot_track_scatter",
        "plot_original_sample_scatter",
    }:
        raise ValueError(
            "job.task must be 'plot_scatter_values', 'plot_line', 'plot_contour_map', 'plot_track_scatter', 'plot_original_sample_scatter', or 'plot_multi_batch_scatter'"
        )

    inputs = job.get("inputs") or {}
    outputs = job.get("outputs") or {}
    options = job.get("options") or {}
    image_formats = _resolve_image_formats(outputs, options)

    if task == "plot_multi_batch_scatter":
        _validate_common_plot_options(options, allow_map_elements=False)
        from plotting_functions.plotting.plot_multi_batch_scatter import plot_multi_batch_scatter

        data_dir = _resolve_path(inputs.get("data_dir", inputs.get("dir")), name="inputs.data_dir")
        output_png_path = _resolve_output_path(outputs, image_formats)
        result = plot_multi_batch_scatter(
            data_dir,
            output_png_path,
            html_path=outputs.get("html"),
            summary_json_path=outputs.get("summary_json"),
            file_glob=str(inputs.get("glob", options.get("glob", "*.txt"))),
            recursive=bool(inputs.get("recursive", options.get("recursive", False))),
            coordinate_mode=str(options.get("coordinate_mode", "projected")),
            x_col=options.get("x_col"),
            y_col=options.get("y_col"),
            label_from=str(options.get("label_from", "stem")),
            title=options.get("title"),
            xlabel=options.get("xlabel"),
            ylabel=options.get("ylabel"),
            figsize=_pair(options.get("figsize"), (12.0, 9.0)),
            dpi=int(options.get("dpi", 300)),
            marker=str(options.get("marker", "o")),
            point_size=float(options.get("point_size", 8.0)),
            line_width=float(options.get("line_width", 0.8)),
            alpha=float(options.get("alpha", 0.82)),
            connect_points=bool(options.get("connect_points", True)),
            show_grid=bool(options.get("show_grid", True)),
            equal_aspect=bool(options.get("equal_aspect", True)),
            max_points_per_batch=_optional_int(options.get("max_points_per_batch")),
            colors=options.get("colors"),
            image_formats=image_formats,
        )

    elif task == "plot_scatter_values":
        _validate_common_plot_options(options, allow_map_elements=True)
        from plotting_functions.plotting.plot_scatter_values_csv import plot_scatter_values_csv

        csv_path = inputs.get("values_csv")
        csv_input = _resolve_path(csv_path, name="inputs.values_csv")
        output_png_path = _resolve_output_path(outputs, image_formats)
        result = plot_scatter_values_csv(
            csv_input,
            output_png_path,
            x_col=str(options.get("x_col", "x")),
            y_col=str(options.get("y_col", "y")),
            value_col=str(options.get("value_col", "value")),
            title=options.get("title"),
            xlabel=options.get("xlabel"),
            ylabel=options.get("ylabel"),
            figsize=_pair(options.get("figsize"), (10.0, 8.0)),
            dpi=int(options.get("dpi", 300)),
            cmap=str(options.get("cmap", "viridis")),
            marker=str(options.get("marker", "o")),
            point_size=float(options.get("point_size", 24.0)),
            alpha=float(options.get("alpha", 0.9)),
            vmin=options.get("vmin"),
            vmax=options.get("vmax"),
            clip_quantiles=options.get("clip_quantiles", (0.01, 0.99)),
            show_grid=bool(options.get("show_grid", True)),
            equal_aspect=bool(options.get("equal_aspect", True)),
            colorbar_label=options.get("colorbar_label"),
            value_mapping=str(options.get("value_mapping", "color")),
            map_frame=(options.get("map_elements") or {}).get("frame"),
            coordinate_grid=(options.get("map_elements") or {}).get("coordinate_grid"),
            scale_bar=(options.get("map_elements") or {}).get("scale_bar"),
            north_arrow=(options.get("map_elements") or {}).get("north_arrow"),
            map_notes=(options.get("map_elements") or {}).get("notes"),
            text_options=options.get("text"),
            image_formats=image_formats,
        )

    elif task == "plot_line":
        _validate_common_plot_options(options, allow_map_elements=False)
        from plotting_functions.plotting.plot_line_csv import plot_line_csv

        html_path = outputs.get("html")
        unsupported_input_keys = sorted(set(inputs) & {"path", "values_csv"})
        if unsupported_input_keys:
            raise ValueError(
                "plot_line uses job.inputs.csv only; "
                f"unsupported input keys: {unsupported_input_keys}"
            )
        unsupported_option_keys = sorted(set(options) & {"line_mode"})
        if unsupported_option_keys:
            raise ValueError(
                "plot_line uses job.options.smooth only for curve smoothing; "
                f"unsupported option keys: {unsupported_option_keys}"
            )
        csv_path = inputs.get("csv")
        csv_input = _resolve_path(csv_path, name="inputs.csv")
        output_png_path = _resolve_output_path(outputs, image_formats)
        result = plot_line_csv(
            csv_input,
            output_png_path,
            x_col=options.get("x_col"),
            y_col=options.get("y_col"),
            y_cols=options.get("y_cols"),
            group_col=options.get("group_col"),
            title=options.get("title"),
            xlabel=options.get("xlabel"),
            ylabel=options.get("ylabel"),
            figsize=_pair(options.get("figsize"), (10.0, 5.5)),
            dpi=int(options.get("dpi", 300)),
            line_style=str(options.get("line_style", "-")),
            line_width=float(options.get("line_width", 1.8)),
            line_color=options.get("line_color"),
            colors=options.get("colors"),
            marker=options.get("marker", "o"),
            marker_size=float(options.get("marker_size", 3.5)),
            markevery=_optional_int(options.get("markevery")),
            alpha=float(options.get("alpha", 0.95)),
            smooth=bool(options.get("smooth", False)),
            smooth_points=int(options.get("smooth_points", 300)),
            show_grid=bool(options.get("show_grid", True)),
            legend=options.get("legend"),
            xlim=options.get("xlim"),
            ylim=options.get("ylim"),
            text_options=options.get("text"),
            image_formats=image_formats,
            html_path=_resolve_path(html_path, name="outputs.html") if html_path else None,
            html_options=options.get("html"),
        )

    elif task == "plot_track_scatter":
        _validate_common_plot_options(options, allow_map_elements=True)
        from plotting_functions.plotting.scatter_facade import render_track_scatter_figure_from_standardized_data

        input_path = inputs.get("path")
        resolved_input = _resolve_path(input_path, name="inputs.path")
        output_png_path = _resolve_output_path(outputs, image_formats)
        result = render_track_scatter_figure_from_standardized_data(
            resolved_input,
            output_png_path,
            x_field=str(options.get("x_field", "x_coord")),
            y_field=str(options.get("y_field", "y_coord")),
            value_field=str(options.get("value_field", "value")),
            coordinate_mode=str(options.get("coordinate_mode", "projected")),
            excel_sheet=inputs.get("sheet", 0),
            title=options.get("title"),
            xlabel=options.get("xlabel"),
            ylabel=options.get("ylabel"),
            figsize=options.get("figsize"),
            dpi=int(options.get("dpi", 300)),
            point_size=float(options.get("point_size", 4.0)),
            color=str(options.get("color", "#333333")),
            marker=str(options.get("marker", "o")),
            alpha=float(options.get("alpha", 0.7)),
            show_grid=bool(options.get("show_grid", False)),
            equal_aspect=bool(options.get("equal_aspect", True)),
            map_elements=options.get("map_elements"),
            text_options=options.get("text"),
            image_formats=image_formats,
        )

    elif task == "plot_original_sample_scatter":
        _validate_common_plot_options(options, allow_map_elements=True)
        from plotting_functions.plotting.scatter_facade import render_sample_scatter_figure_from_extracted_values

        input_path = inputs.get("path")
        resolved_input = _resolve_path(input_path, name="inputs.path")
        output_png_path = _resolve_output_path(outputs, image_formats)
        result = render_sample_scatter_figure_from_extracted_values(
            resolved_input,
            output_png_path,
            x_field=str(options.get("x_field", "x")),
            y_field=str(options.get("y_field", "y")),
            value_field=str(options.get("value_field", "value")),
            coordinate_mode=str(options.get("coordinate_mode", "custom")),
            excel_sheet=inputs.get("sheet", 0),
            title=options.get("title"),
            xlabel=options.get("xlabel"),
            ylabel=options.get("ylabel"),
            figsize=options.get("figsize"),
            dpi=int(options.get("dpi", 300)),
            marker=str(options.get("marker", "o")),
            point_size=float(options.get("point_size", 24.0)),
            alpha=float(options.get("alpha", 0.9)),
            level_count=int(options.get("fill_level_count", 15)),
            fill_colormap=str(options.get("fill_colormap", "viridis")),
            fill_colors=options.get("fill_colors"),
            show_grid=bool(options.get("show_grid", False)),
            equal_aspect=bool(options.get("equal_aspect", True)),
            map_elements=options.get("map_elements"),
            text_options=options.get("text"),
            image_formats=image_formats,
        )

    else:
        from plotting_functions.plotting.contour_support import build_contour_kwargs_from_job_options
        from plotting_functions.plotting.plot_contour_values_csv import plot_contour_values_csv

        # plot_contour_map
        grid_csv = inputs.get("grid_csv")
        grid_csv_path = _resolve_path(grid_csv, name="inputs.grid_csv")
        output_png_path = _resolve_output_path(outputs, image_formats)
        contour_kwargs = build_contour_kwargs_from_job_options(options)
        result = plot_contour_values_csv(
            grid_csv_path,
            output_png_path,
            **contour_kwargs,
            image_formats=image_formats,
        )

    return {
        "task": task,
        "inputs": {**inputs},
        "outputs": _result_outputs(result),
        "plot": result.metadata,
    }


def _pair(value, default):
    if value is None:
        return default
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (float(value[0]), float(value[1]))
    raise ValueError("Expected a 2-item list/tuple")


def _optional_int(value) -> int | None:
    if value is None:
        return None
    return int(value)
