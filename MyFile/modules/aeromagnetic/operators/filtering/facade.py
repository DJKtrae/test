from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .cleaning.hampel_filter import apply_hampel_filter
from .cleaning.median_filter import apply_median_filter
from .cleaning.value_range_filter import filter_value_range
from .cleaning.wavelet_denoise import apply_wavelet_denoise
from .frequency.butterworth_filter import apply_butterworth_filter
from .smoothing.gaussian_grid_filter import apply_gaussian_grid_filter
from .smoothing.median_grid_filter import apply_median_grid_filter
from .smoothing.savgol_filter import apply_savgol_filter
from .types import FilterResult


GRID_METHODS = {("smoothing", "gaussian_grid"), ("smoothing", "median_grid")}
SERIES_METHODS = {
    ("cleaning", "value_range"),
    ("cleaning", "median"),
    ("cleaning", "hampel"),
    ("cleaning", "wavelet_denoise"),
    ("smoothing", "savgol"),
    ("frequency", "butterworth"),
}
VALID_DATA_KINDS = {"series", "grid"}
DEFAULT_COLUMN_INDEX_BASE = 0


def _as_1d_array(data: Any) -> np.ndarray:
    values = np.asarray(data, dtype=float)
    if values.ndim != 1:
        raise ValueError("filter expects a 1D array.")
    return values


def _grid_frame_to_array(frame: pd.DataFrame, x_col: str, y_col: str, value_col: str) -> tuple[np.ndarray, pd.DataFrame]:
    required = {x_col, y_col, value_col}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"grid data is missing required columns: {sorted(missing)}")

    grid = frame.pivot(index=y_col, columns=x_col, values=value_col).sort_index().sort_index(axis=1)
    return grid.to_numpy(dtype=float), grid


def _grid_array_to_frame(grid_values: np.ndarray, template: pd.DataFrame, x_col: str, y_col: str, value_col: str) -> pd.DataFrame:
    output = (
        pd.DataFrame(grid_values, index=template.index, columns=template.columns)
        .stack(future_stack=True)
        .rename(value_col)
        .reset_index()
    )
    return output[[y_col, x_col, value_col]].rename(columns={y_col: y_col, x_col: x_col})[[x_col, y_col, value_col]]


def _normalize_data_kind(value: Any | None) -> str:
    data_kind = str(value or "series").strip().lower()
    if data_kind not in VALID_DATA_KINDS:
        raise ValueError("input.data_kind must be one of: series, grid")
    return data_kind


def _validate_method_data_kind(category_key: str, method_key: str, data_kind: str) -> None:
    method = (category_key, method_key)
    if method in GRID_METHODS:
        if data_kind != "grid":
            raise ValueError(f"{category_key}/{method_key} requires data_kind='grid'.")
        return
    if method in SERIES_METHODS:
        if data_kind != "series":
            raise ValueError(f"{category_key}/{method_key} requires data_kind='series'.")
        return
    raise ValueError(f"Unsupported filter: {category_key}/{method_key}")


def _merge_grid_column(
    frame: pd.DataFrame,
    filtered_grid: np.ndarray,
    grid_template: pd.DataFrame,
    x_col: str,
    y_col: str,
    value_col: str,
) -> pd.DataFrame:
    filtered_frame = _grid_array_to_frame(filtered_grid, grid_template, x_col, y_col, value_col)
    lookup = filtered_frame.set_index([x_col, y_col])[value_col]
    keys = pd.MultiIndex.from_frame(frame[[x_col, y_col]])
    output = frame.copy()
    output[value_col] = lookup.reindex(keys).to_numpy()
    return output


def _resolve_header(frame: pd.DataFrame, header: str, field_name: str, job: dict[str, Any]) -> str:
    if header in frame.columns:
        return header
    normalized = _normalize_header(header, job)
    matches = [column for column in frame.columns if _normalize_header(str(column), job) == normalized]
    if len(matches) == 1:
        return str(matches[0])
    if len(matches) > 1:
        raise ValueError(f"{field_name} header is ambiguous: {header}")
    raise ValueError(f"input.path is missing {field_name} header: {header}")


def _normalize_header(value: str, job: dict[str, Any]) -> str:
    column_match = job.get("column_match", {})
    if column_match.get("strip", True):
        value = value.strip()
    if column_match.get("case_sensitive", True):
        return value
    return value.casefold()


def _resolve_index(frame: pd.DataFrame, index_value: int, field_name: str, base: int) -> str:
    zero_based = index_value - base
    if zero_based < 0 or zero_based >= len(frame.columns):
        raise ValueError(f"{field_name} index {index_value} is out of range for {len(frame.columns)} columns with base {base}")
    return str(frame.columns[zero_based])


def _resolve_column_name(frame: pd.DataFrame, spec: Any, field_name: str, job: dict[str, Any]) -> str:
    if isinstance(spec, str):
        return _resolve_header(frame, spec, field_name, job)
    if isinstance(spec, int) and not isinstance(spec, bool):
        base = int(job.get("column_index_base", DEFAULT_COLUMN_INDEX_BASE))
        return _resolve_index(frame, spec, field_name, base)
    if isinstance(spec, dict):
        if "header" in spec:
            return _resolve_header(frame, str(spec["header"]), field_name, job)
        if "name" in spec:
            return _resolve_header(frame, str(spec["name"]), field_name, job)
        if "index" in spec:
            return _resolve_index(frame, int(spec["index"]), field_name, 0)
        if "number" in spec:
            return _resolve_index(frame, int(spec["number"]), field_name, 1)
    raise ValueError(f"{field_name} must be a header string, integer index, or selector object")


def _resolve_coordinate_columns(frame: pd.DataFrame, input_config: dict[str, Any], job: dict[str, Any]) -> tuple[str, str]:
    columns = input_config.get("columns", {})
    x_spec = columns.get("x", "x")
    y_spec = columns.get("y", "y")
    x_col = _resolve_column_name(frame, x_spec, "input.columns.x", job)
    y_col = _resolve_column_name(frame, y_spec, "input.columns.y", job)
    if x_col == y_col:
        raise ValueError(f"input.columns.x and input.columns.y resolve to the same column: {x_col}")
    return x_col, y_col


def _resolve_value_column_list(
    frame: pd.DataFrame,
    specs: list[Any],
    job: dict[str, Any],
    coordinate_columns: set[str],
) -> list[str]:
    resolved: list[str] = []
    for index, item in enumerate(specs):
        column = _resolve_column_name(frame, item, f"input.value_columns[{index}]", job)
        if column in coordinate_columns:
            raise ValueError(f"input.value_columns must not include coordinate column: {column}")
        if column in resolved:
            raise ValueError(f"input.value_columns contains duplicate column: {column}")
        resolved.append(column)
    return resolved


def _is_numeric_like(series: pd.Series) -> bool:
    return pd.to_numeric(series, errors="coerce").notna().any()


def _infer_mode(job: dict[str, Any], input_config: dict[str, Any]) -> str:
    if "mode" in job:
        return str(job["mode"]).strip().lower()
    if "value_column" in input_config:
        return "single"
    if isinstance(input_config.get("value_columns"), list):
        return "custom"
    if input_config.get("value_columns") == "all_numeric":
        return "all"
    return "single"


def _resolve_filter_columns(
    frame: pd.DataFrame,
    job: dict[str, Any],
    input_config: dict[str, Any],
    x_col: str | None,
    y_col: str | None,
) -> tuple[str, list[str]]:
    mode = _infer_mode(job, input_config)
    coordinate_columns = {column for column in (x_col, y_col) if column is not None}
    if mode == "single":
        return mode, [_resolve_column_name(frame, input_config.get("value_column", "value"), "input.value_column", job)]
    if mode == "custom":
        specs = input_config.get("value_columns")
        if not isinstance(specs, list):
            raise ValueError("mode=custom requires input.value_columns list")
        return mode, _resolve_value_column_list(frame, specs, job, coordinate_columns)
    if mode == "all":
        spec = input_config.get("value_columns", "all_numeric")
        if spec == "all_numeric":
            columns = [column for column in frame.columns if column not in coordinate_columns and _is_numeric_like(frame[column])]
        elif isinstance(spec, list):
            columns = _resolve_value_column_list(frame, spec, job, coordinate_columns)
        else:
            raise ValueError("mode=all input.value_columns must be 'all_numeric' or a list of column selectors")
        if not columns:
            raise ValueError("no numeric value columns were selected for filtering")
        return mode, columns
    raise ValueError("job.mode must be one of: single, custom, all")


def run_filter(
    data: pd.DataFrame | np.ndarray,
    *,
    category: str,
    method: str,
    options: dict[str, Any] | None = None,
    value_col: str = "value",
    data_kind: str = "series",
    x_col: str = "x",
    y_col: str = "y",
) -> FilterResult:
    options = dict(options or {})
    category_key = str(category).strip().lower()
    method_key = str(method).strip().lower()
    normalized_data_kind = _normalize_data_kind(data_kind)
    _validate_method_data_kind(category_key, method_key, normalized_data_kind)

    if category_key == "cleaning" and method_key == "value_range":
        if not isinstance(data, pd.DataFrame):
            raise ValueError("value_range requires a DataFrame.")
        result = filter_value_range(data, value_col=value_col, **options)
        return FilterResult(
            result,
            {"category": category_key, "method": method_key, "data_kind": normalized_data_kind, "value_column": value_col, "options": options},
        )

    if category_key == "smoothing" and method_key in {"gaussian_grid", "median_grid"}:
        if not isinstance(data, pd.DataFrame):
            raise ValueError(f"{method_key} requires a grid DataFrame with coordinate and value columns.")
        grid_values, grid_template = _grid_frame_to_array(data, x_col, y_col, value_col)
        if method_key == "gaussian_grid":
            filtered_grid, metadata = apply_gaussian_grid_filter(grid_values, **options)
        else:
            filtered_grid, metadata = apply_median_grid_filter(grid_values, **options)
        metadata.update({"category": category_key, "data_kind": normalized_data_kind, "value_column": value_col, "options": options})
        return FilterResult(_merge_grid_column(data, filtered_grid, grid_template, x_col, y_col, value_col), metadata)

    if isinstance(data, pd.DataFrame):
        working = data.copy()
        values = _as_1d_array(working[value_col].to_numpy())
    else:
        values = _as_1d_array(data)
        working = None

    metadata: dict[str, Any]
    if category_key == "cleaning" and method_key == "median":
        filtered = apply_median_filter(values, **options)
        metadata = {"category": category_key, "method": method_key, "options": options}
    elif category_key == "cleaning" and method_key == "hampel":
        filtered, metadata = apply_hampel_filter(values, **options)
        metadata.update({"category": category_key, "options": options})
    elif category_key == "cleaning" and method_key == "wavelet_denoise":
        filtered, metadata = apply_wavelet_denoise(values, **options)
        metadata.update({"category": category_key, "options": options})
    elif category_key == "smoothing" and method_key == "savgol":
        filtered = apply_savgol_filter(values, **options)
        metadata = {"category": category_key, "method": method_key, "options": options}
    elif category_key == "frequency" and method_key == "butterworth":
        filtered, metadata = apply_butterworth_filter(values, **options)
        metadata.update({"category": category_key, "options": options})
    else:
        raise ValueError(f"Unsupported filter: {category_key}/{method_key}")

    metadata.update({"data_kind": normalized_data_kind, "value_column": value_col})
    if working is not None:
        working[value_col] = filtered
        return FilterResult(working, metadata)
    return FilterResult(filtered, metadata)


def run_filter_job(job_path: str | Path) -> dict[str, Any]:
    path = Path(job_path)
    job = json.loads(path.read_text(encoding="utf-8"))
    input_config = job["input"]
    input_path = Path(input_config["path"])
    output_path = Path(job["output"]["path"])
    data_kind = _normalize_data_kind(input_config.get("data_kind"))

    data: pd.DataFrame | np.ndarray = pd.read_csv(input_path)
    x_col: str | None = None
    y_col: str | None = None
    if data_kind == "grid" or _infer_mode(job, input_config) == "all":
        x_col, y_col = _resolve_coordinate_columns(data, input_config, job)
    mode, value_columns = _resolve_filter_columns(data, job, input_config, x_col, y_col)
    metadata: list[dict[str, Any]] = []
    for step in job.get("steps", []):
        step_metadata: list[dict[str, Any]] = []
        for value_col in value_columns:
            result = run_filter(
                data,
                category=step["category"],
                method=step["method"],
                options=step.get("options", {}),
                value_col=value_col,
                data_kind=data_kind,
                x_col=x_col or "x",
                y_col=y_col or "y",
            )
            data = result.data
            step_metadata.append(result.metadata)
        metadata.append(
            {
                "category": str(step["category"]).strip().lower(),
                "method": str(step["method"]).strip().lower(),
                "data_kind": data_kind,
                "columns": value_columns,
                "column_results": step_metadata,
            }
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, pd.DataFrame):
        data.to_csv(output_path, index=False)
        row_count = len(data)
    else:
        pd.DataFrame({value_columns[0]: data}).to_csv(output_path, index=False)
        row_count = int(data.size)

    return {
        "job": str(path),
        "input": str(input_path),
        "output": str(output_path),
        "row_count": row_count,
        "mode": mode,
        "data_kind": data_kind,
        "filtered_columns": value_columns,
        "steps": metadata,
    }
