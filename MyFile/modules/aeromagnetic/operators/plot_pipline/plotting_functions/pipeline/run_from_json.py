from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from plotting_functions.common.models import DataRunArtifacts, GridResult, PlotResult
from plotting_functions.data.facade import extract_extracted_values_from_standardized_data

IMAGE_OUTPUT_KEYS = ("png", "jpg", "jpeg", "svg", "pdf")


@dataclass
class PipelineContext:
    job: dict[str, Any]
    task_name: str
    output_dir: Path
    inputs: dict[str, Any]
    options: dict[str, Any]
    outputs: dict[str, Any]
    data_artifacts: DataRunArtifacts | None = None
    grid_result: GridResult | None = None
    plot_result: PlotResult | None = None
    plot_task: str | None = None


def load_job_json(path: str | Path) -> dict[str, Any]:
    file_path = Path(path).resolve()
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return json.loads(file_path.read_text(encoding=encoding))
        except Exception:
            continue
    return json.loads(file_path.read_text())


def generate_contour_outputs_from_raw_table_job(job: dict[str, Any]) -> dict[str, Any]:
    return _summarize_context(run_pipeline_job(job, default_task_name="generate_contour_outputs_from_raw_table_job"))


def generate_scatter_outputs_from_standardized_table_job(job: dict[str, Any]) -> dict[str, Any]:
    return _summarize_context(
        run_pipeline_job(job, default_task_name="generate_scatter_outputs_from_standardized_table_job")
    )


def run_contour_pipeline_from_json_job(job_or_path: dict[str, Any] | str | Path) -> dict[str, Any]:
    return _summarize_context(
        run_pipeline_job(job_or_path, default_task_name="generate_contour_outputs_from_raw_table_job")
    )


def run_pipeline_job(
    job_or_path: dict[str, Any] | str | Path,
    *,
    default_task_name: str | None = None,
) -> PipelineContext:
    job = load_job_json(job_or_path) if isinstance(job_or_path, (str, Path)) else job_or_path
    context = _build_pipeline_context(job, default_task_name=default_task_name)
    if context.task_name in {"plot_multi_batch_scatter", "generate_multi_batch_scatter"}:
        _run_plot_job_step(context)
    elif context.task_name == "generate_scatter_outputs_from_standardized_table_job":
        _run_scatter_plot_step(context)
    elif context.task_name == "plot_track_scatter":
        _run_track_scatter_plot_step(context)
    elif context.task_name == "plot_original_sample_scatter":
        _run_sample_scatter_plot_step(context)
    elif context.task_name == "data_extract":
        _extract_values_step(context)
    elif context.task_name in {"plot_contour_map", "plot_scatter_values", "plot_line"}:
        _run_plot_job_step(context)
    else:
        _extract_values_step(context)
        _interpolate_grid_step(context)
        _render_contour_plot_step(context)
    return context


def _build_pipeline_context(job: dict[str, Any], *, default_task_name: str | None = None) -> PipelineContext:
    inputs = job.get("inputs") or {}
    options = job.get("options") or {}
    outputs = job.get("outputs") or {}
    _validate_common_plot_options(options)
    task_name = str(job.get("task") or default_task_name or "generate_contour_outputs_from_raw_table_job")
    output_dir = Path(outputs.get("dir") or outputs.get("output_dir") or _default_output_dir_for_task(task_name)).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    return PipelineContext(
        job=job,
        task_name=task_name,
        output_dir=output_dir,
        inputs=inputs,
        options=options,
        outputs=outputs,
    )


def _validate_common_plot_options(options: dict[str, Any]) -> None:
    if not isinstance(options, dict):
        raise ValueError("job.options must be an object")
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
    map_elements = options.get("map_elements") or {}
    if isinstance(map_elements, dict):
        scale_bar = map_elements.get("scale_bar") or {}
        if isinstance(scale_bar, dict) and "height_fraction" in scale_bar:
            raise ValueError("Use job.options.map_elements.scale_bar.tick_height_fraction; unsupported scale_bar key: height_fraction")


def _resolve_image_formats(outputs: dict[str, Any], options: dict[str, Any]) -> list[str] | None:
    formats = options.get("image_formats", outputs.get("image_formats"))
    if formats is not None:
        if isinstance(formats, str):
            return [formats]
        return [str(value) for value in formats]

    declared_formats = [image_format for image_format in IMAGE_OUTPUT_KEYS if outputs.get(image_format)]
    return declared_formats or None


def _resolve_plot_output_path(
    context: PipelineContext,
    *,
    default_name: str,
    image_formats: list[str] | None,
) -> Path:
    output_path = context.outputs.get("png")
    if output_path is None and image_formats:
        for image_format in image_formats:
            output_path = context.outputs.get(str(image_format).lower())
            if output_path is not None:
                break
    if output_path is None:
        output_path = context.output_dir / default_name
    path = Path(output_path)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    return path


def _apply_declared_image_outputs(plot_result: PlotResult, outputs: dict[str, Any]) -> PlotResult:
    image_paths = plot_result.metadata.get("image_paths") or plot_result.metadata.get("image_outputs")
    if not isinstance(image_paths, dict):
        image_paths = {plot_result.image_path.suffix.lstrip(".").lower() or "png": str(plot_result.image_path)}

    updated_paths: dict[str, str] = {str(fmt): str(path) for fmt, path in image_paths.items()}
    for image_format in IMAGE_OUTPUT_KEYS:
        requested = outputs.get(image_format)
        if not requested:
            continue
        actual = updated_paths.get(image_format)
        if actual is None:
            continue
        requested_path = Path(requested)
        if not requested_path.is_absolute():
            requested_path = (Path.cwd() / requested_path).resolve()
        actual_path = Path(actual).resolve()
        if actual_path != requested_path:
            requested_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(actual_path, requested_path)
        updated_paths[image_format] = str(requested_path)

    primary_format = plot_result.image_path.suffix.lstrip(".").lower() or "png"
    primary_path = Path(updated_paths.get(primary_format, str(plot_result.image_path)))
    metadata = dict(plot_result.metadata)
    metadata["image_formats"] = list(updated_paths.keys())
    metadata["image_paths"] = updated_paths
    return PlotResult(task_name=plot_result.task_name, image_path=primary_path, metadata=metadata)


def _default_output_dir_for_task(task_name: str) -> str:
    if task_name in {
        "generate_multi_batch_scatter",
        "plot_multi_batch_scatter",
        "generate_scatter_outputs_from_standardized_table_job",
        "plot_original_sample_scatter",
        "plot_track_scatter",
    }:
        return "Output/pipeline_scatter"
    return "Output/pipeline_contour"


def _extract_values_step(context: PipelineContext) -> None:
    context.data_artifacts = extract_extracted_values_from_standardized_data(
        context.inputs.get("path"),
        value=context.options.get("value"),
        x=context.options.get("x"),
        y=context.options.get("y"),
        coordinate_mode=str(context.options.get("coordinate_mode", "auto")),
        index_base=int(context.options.get("index_base", 1)),
        sheet=context.inputs.get("sheet", 0),
        extract=context.options.get("extract"),
        write_data_tables=bool(context.options.get("write_data_tables", False)),
        output_dir=context.output_dir,
    )


def _interpolate_grid_step(context: PipelineContext) -> None:
    from plotting_functions.interpolation.facade import generate_contour_surface_from_extracted_values

    interpolation_method = str(context.options.get("interpolation_method", "cubic")).strip().lower()
    interpolation_kwargs: dict[str, Any] = {
        "grid_points_x": int(context.options.get("grid_points_x", 200)),
        "grid_points_y": int(context.options.get("grid_points_y", 200)),
    }
    if interpolation_method == "idw":
        interpolation_kwargs["power"] = float(context.options.get("power", 2.0))
        interpolation_kwargs["neighbors"] = int(context.options.get("neighbors", 12))
    elif interpolation_method == "kriging":
        interpolation_kwargs["variogram_model"] = str(context.options.get("variogram_model", "spherical"))
    elif interpolation_method == "spl":
        interpolation_kwargs["smoothing_factor"] = context.options.get("smoothing_factor")

    context.grid_result = generate_contour_surface_from_extracted_values(
        context.output_dir / "extracted_values.csv",
        method=interpolation_method,
        x_field="x",
        y_field="y",
        value_field="value",
        coordinate_mode="custom",
        output_path=context.output_dir / "contour_grid.csv",
        **interpolation_kwargs,
    )


def _render_contour_plot_step(context: PipelineContext) -> None:
    from plotting_functions.plotting.contour_facade import render_contour_figure_from_grid_result

    if context.grid_result is None:
        raise ValueError("grid_result is required before rendering contour output")
    context.plot_result = render_contour_figure_from_grid_result(
        context.grid_result,
        context.output_dir / "contour_map.png",
        title=context.options.get("title"),
        xlabel=context.options.get("xlabel", "x"),
        ylabel=context.options.get("ylabel", "y"),
        colorbar_label=context.options.get("colorbar_label", "value"),
        fill_level_method=str(context.options.get("fill_level_method", "cumulative_freq")),
        fill_level_count=int(context.options.get("fill_level_count", 15)),
        fill_level_values=context.options.get("fill_level_values"),
        fill_colormap=str(context.options.get("fill_colormap", "viridis")),
        fill_colors=context.options.get("fill_colors"),
        contour_line_values=context.options.get("contour_line_values"),
        contour_highlight_values=context.options.get("contour_highlight_values"),
        contour_line_color=str(context.options.get("contour_line_color", "black")),
        contour_line_width=float(context.options.get("contour_line_width", 0.6)),
        contour_highlight_width=context.options.get("contour_highlight_width"),
        contour_label_fmt=context.options.get("contour_label_fmt"),
        figsize=context.options.get("figsize"),
        dpi=int(context.options.get("dpi", 300)),
        image_formats=context.options.get("image_formats"),
        map_frame=context.options.get("map_frame"),
        coordinate_grid=context.options.get("coordinate_grid"),
        scale_bar=context.options.get("scale_bar"),
        north_arrow=context.options.get("north_arrow"),
        map_notes=context.options.get("map_notes"),
        legend_options=context.options.get("legend_options"),
        colorbar_options=context.options.get("colorbar_options"),
        text_options=context.options.get("text"),
    )


def _run_scatter_plot_step(context: PipelineContext) -> None:
    plot_task = str(context.job.get("task") or context.options.get("plot_task") or "plot_original_sample_scatter")
    context.plot_task = plot_task
    if plot_task == "plot_track_scatter":
        _run_track_scatter_plot_step(context)
        return
    _run_sample_scatter_plot_step(context)


def _run_track_scatter_plot_step(context: PipelineContext) -> None:
    from plotting_functions.plotting.scatter_facade import render_track_scatter_figure_from_standardized_data

    image_formats = _resolve_image_formats(context.outputs, context.options)
    context.plot_task = "plot_track_scatter"
    context.plot_result = render_track_scatter_figure_from_standardized_data(
        context.inputs.get("path"),
        _resolve_plot_output_path(context, default_name="track_scatter.png", image_formats=image_formats),
        x_field=str(context.options.get("x_field", "x_coord")),
        y_field=str(context.options.get("y_field", "y_coord")),
        value_field=str(context.options.get("value_field", "value")),
        coordinate_mode=str(context.options.get("coordinate_mode", "projected")),
        excel_sheet=context.inputs.get("sheet", 0),
        title=context.options.get("title"),
        xlabel=context.options.get("xlabel"),
        ylabel=context.options.get("ylabel"),
        figsize=context.options.get("figsize"),
        dpi=int(context.options.get("dpi", 300)),
        point_size=float(context.options.get("point_size", 4.0)),
        color=str(context.options.get("color", "#333333")),
        marker=str(context.options.get("marker", "o")),
        alpha=float(context.options.get("alpha", 0.7)),
        show_grid=bool(context.options.get("show_grid", False)),
        equal_aspect=bool(context.options.get("equal_aspect", True)),
        map_elements=context.options.get("map_elements"),
        text_options=context.options.get("text"),
        image_formats=image_formats,
    )
    context.plot_result = _apply_declared_image_outputs(context.plot_result, context.outputs)


def _run_plot_job_step(context: PipelineContext) -> None:
    from plotting_functions.plotting.run_from_json import run_plot_job

    context.plot_task = context.task_name
    context.plot_result = run_plot_job(context.job)


def _run_sample_scatter_plot_step(context: PipelineContext) -> None:
    from plotting_functions.plotting.scatter_facade import render_sample_scatter_figure_from_extracted_values

    image_formats = _resolve_image_formats(context.outputs, context.options)
    context.plot_task = "plot_original_sample_scatter"
    context.plot_result = render_sample_scatter_figure_from_extracted_values(
        context.inputs.get("path"),
        _resolve_plot_output_path(context, default_name="sample_scatter.png", image_formats=image_formats),
        x_field=str(context.options.get("x_field", "x")),
        y_field=str(context.options.get("y_field", "y")),
        value_field=str(context.options.get("value_field", "value")),
        coordinate_mode=str(context.options.get("coordinate_mode", "custom")),
        excel_sheet=context.inputs.get("sheet", 0),
        title=context.options.get("title"),
        xlabel=context.options.get("xlabel"),
        ylabel=context.options.get("ylabel"),
        figsize=context.options.get("figsize"),
        dpi=int(context.options.get("dpi", 300)),
        marker=str(context.options.get("marker", "o")),
        point_size=float(context.options.get("point_size", 24.0)),
        alpha=float(context.options.get("alpha", 0.9)),
        level_count=int(context.options.get("fill_level_count", 15)),
        fill_colormap=str(context.options.get("fill_colormap", "viridis")),
        fill_colors=context.options.get("fill_colors"),
        show_grid=bool(context.options.get("show_grid", False)),
        equal_aspect=bool(context.options.get("equal_aspect", True)),
        map_elements=context.options.get("map_elements"),
        text_options=context.options.get("text"),
        image_formats=image_formats,
    )
    context.plot_result = _apply_declared_image_outputs(context.plot_result, context.outputs)


def _summarize_context(context: PipelineContext) -> dict[str, Any]:
    result = {
        "task": context.task_name,
        "output_dir": str(context.output_dir),
    }
    if context.data_artifacts is not None:
        result["data"] = _summarize_data_artifacts(context.data_artifacts)
    if context.grid_result is not None:
        result["grid"] = _summarize_grid_result(context.grid_result)
    if context.plot_result is not None:
        result["plot"] = _summarize_plot_result(context.plot_result)
    if context.plot_task is not None:
        result["plot_task"] = context.plot_task
    return result


def _summarize_data_artifacts(artifacts: DataRunArtifacts) -> dict[str, Any]:
    return {
        "rows": int(len(artifacts.extracted_values)),
        "columns": list(artifacts.standardized_frame.columns),
        "run_params": artifacts.run_params,
    }


def _summarize_grid_result(grid_result: GridResult) -> dict[str, Any]:
    return {
        "method": grid_result.method,
        "rows": int(len(grid_result.grid_frame)),
        "metadata": grid_result.metadata,
        "output_path": str(grid_result.output_path) if grid_result.output_path is not None else None,
    }


def _summarize_plot_result(plot_result: PlotResult) -> dict[str, Any]:
    return {
        "task_name": plot_result.task_name,
        "image_path": str(plot_result.image_path),
        "metadata": plot_result.metadata,
    }
