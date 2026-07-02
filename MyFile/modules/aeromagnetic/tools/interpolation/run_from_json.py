from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd


TOOL_VERSION = "v0.1.0"
REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
PROJECT_ROOT = Path.cwd()
MODULE_ROOT = Path(__file__).resolve().parents[2]
PLOT_OPERATOR_ROOT = MODULE_ROOT / "operators" / "plot_pipline"
COORDINATE_KEYS = ("x", "y")
DEFAULT_COLUMN_INDEX_BASE = 0


def run_job(job_or_path: dict[str, Any] | str | Path) -> dict[str, Any]:
    job = load_job(resolve_path(job_or_path)) if isinstance(job_or_path, (str, Path)) else validate_job(dict(job_or_path))
    mode = str(job.get("mode") or infer_mode(job)).strip().lower()
    if mode == "single":
        summary = run_single(job)
    elif mode == "custom":
        summary = run_custom(job)
    elif mode == "all":
        summary = run_all(job)
    else:
        raise ValueError("job.mode must be one of: single, custom, all")
    summary.update({"status": "success", "tool": "interpolation", "tool_version": TOOL_VERSION, "error_code": None})
    return summary


def run_single(job: dict[str, Any]) -> dict[str, Any]:
    if "value_column" not in job:
        raise ValueError("single interpolation requires value_column")
    source, df, x_col, y_col = load_source_frame(job)
    value_col = resolve_column_name(df, job["value_column"], "value_column", job)
    if value_col in {x_col, y_col}:
        raise ValueError(f"value_column must not be a coordinate column: {value_col}")
    grid, implementation_root = interpolate_value_column(job, source, df, x_col, y_col, value_col)
    output_df = grid.rename(columns={"x": x_col, "y": y_col, "value": value_col})
    output_path = write_output(output_df[[x_col, y_col, value_col]], job)
    return build_summary(output_path, job, implementation_root, [value_col])


def run_custom(job: dict[str, Any]) -> dict[str, Any]:
    if "value_columns" not in job or not isinstance(job["value_columns"], list):
        raise ValueError("custom interpolation requires value_columns list")
    source, df, x_col, y_col = load_source_frame(job)
    value_columns = resolve_value_column_list(df, job["value_columns"], job, {x_col, y_col})
    return run_multi_column(job, source, df, x_col, y_col, value_columns)


def run_all(job: dict[str, Any]) -> dict[str, Any]:
    source, df, x_col, y_col = load_source_frame(job)
    value_columns = resolve_all_value_columns(df, job, x_col, y_col)
    return run_multi_column(job, source, df, x_col, y_col, value_columns)


def run_multi_column(
    job: dict[str, Any],
    source: Path,
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    value_columns: list[str],
) -> dict[str, Any]:
    if not value_columns:
        raise ValueError("no value columns were selected for interpolation")
    output_df: pd.DataFrame | None = None
    implementation_root: Path | None = None
    for value_col in value_columns:
        grid, implementation_root = interpolate_value_column(job, source, df, x_col, y_col, value_col)
        if output_df is None:
            output_df = grid[["x", "y"]].rename(columns={"x": x_col, "y": y_col})
        elif len(output_df) != len(grid):
            raise ValueError(f"grid size changed while interpolating column: {value_col}")
        output_df[value_col] = grid["value"].to_numpy()
    if output_df is None or implementation_root is None:
        raise ValueError("no columns were interpolated")
    output_path = write_output(output_df[[x_col, y_col, *value_columns]], job)
    return build_summary(output_path, job, implementation_root, value_columns)


def build_summary(output_path: Path, job: dict[str, Any], implementation_root: Path, columns: list[str]) -> dict[str, Any]:
    return {
        "output_csv": str(output_path),
        "method": job["method"],
        "implementation_root": str(implementation_root),
        "interpolated_columns": columns,
        "used_existing_code": True,
    }


def infer_mode(job: dict[str, Any]) -> str:
    if "value_column" in job:
        return "single"
    if isinstance(job.get("value_columns"), list):
        return "custom"
    return "all"


def resolve_path(path_value: str | Path) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


def load_job(job_path: Path) -> dict[str, Any]:
    return validate_job(json.loads(job_path.read_text(encoding="utf-8")))


def validate_job(job: dict[str, Any]) -> dict[str, Any]:
    if job.get("task") != "interpolate_grid":
        raise ValueError("job.task must be 'interpolate_grid'")
    for field in ("input_csv", "output_csv", "columns", "method"):
        if field not in job:
            raise ValueError(f"job is missing required field: {field}")
    return job


def resolve_implementation_root(job: dict[str, Any]) -> Path:
    root = resolve_path(str(job.get("implementation_root", PLOT_OPERATOR_ROOT))).resolve()
    if not root.exists():
        raise FileNotFoundError(f"implementation_root does not exist: {root}")
    clear_plotting_functions_modules()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root


def clear_plotting_functions_modules() -> None:
    for name in list(sys.modules):
        if name == "plotting_functions" or name.startswith("plotting_functions."):
            del sys.modules[name]


def load_existing_interpolator(job: dict[str, Any]):
    implementation_root = resolve_implementation_root(job)
    from plotting_functions.common.models import LoadedDataset
    from plotting_functions.interpolation import run_interpolation

    return implementation_root, LoadedDataset, run_interpolation


def load_source_frame(job: dict[str, Any]) -> tuple[Path, pd.DataFrame, str, str]:
    source = resolve_path(job["input_csv"])
    if not source.exists():
        raise FileNotFoundError(f"input_csv does not exist: {source}")
    df = pd.read_csv(source)
    columns = job["columns"]
    missing = [f"columns.{key}" for key in COORDINATE_KEYS if key not in columns]
    if missing:
        raise ValueError(f"input_csv is missing coordinate columns: {missing}")
    x_col = resolve_column_name(df, columns["x"], "columns.x", job)
    y_col = resolve_column_name(df, columns["y"], "columns.y", job)
    if x_col == y_col:
        raise ValueError(f"columns.x and columns.y resolve to the same column: {x_col}")
    return source, df, x_col, y_col


def resolve_column_name(df: pd.DataFrame, spec: Any, field_name: str, job: dict[str, Any]) -> str:
    if isinstance(spec, str):
        return resolve_header(df, spec, field_name, job)
    if isinstance(spec, int) and not isinstance(spec, bool):
        base = int(job.get("column_index_base", DEFAULT_COLUMN_INDEX_BASE))
        return resolve_index(df, spec, field_name, base)
    if isinstance(spec, dict):
        if "header" in spec:
            return resolve_header(df, str(spec["header"]), field_name, job)
        if "name" in spec:
            return resolve_header(df, str(spec["name"]), field_name, job)
        if "index" in spec:
            return resolve_index(df, int(spec["index"]), field_name, 0)
        if "number" in spec:
            return resolve_index(df, int(spec["number"]), field_name, 1)
    raise ValueError(f"{field_name} must be a header string, integer index, or selector object")


def resolve_header(df: pd.DataFrame, header: str, field_name: str, job: dict[str, Any]) -> str:
    if header in df.columns:
        return header
    normalized = normalize_header(header, job)
    matches = [column for column in df.columns if normalize_header(str(column), job) == normalized]
    if len(matches) == 1:
        return str(matches[0])
    if len(matches) > 1:
        raise ValueError(f"{field_name} header is ambiguous: {header}")
    raise ValueError(f"input_csv is missing {field_name} header: {header}")


def normalize_header(value: str, job: dict[str, Any]) -> str:
    if job.get("column_match", {}).get("strip", True):
        value = value.strip()
    if job.get("column_match", {}).get("case_sensitive", True):
        return value
    return value.casefold()


def resolve_index(df: pd.DataFrame, index_value: int, field_name: str, base: int) -> str:
    zero_based = index_value - base
    if zero_based < 0 or zero_based >= len(df.columns):
        raise ValueError(f"{field_name} index {index_value} is out of range for {len(df.columns)} columns with base {base}")
    return str(df.columns[zero_based])


def resolve_value_column_list(df: pd.DataFrame, specs: list[Any], job: dict[str, Any], coordinate_columns: set[str]) -> list[str]:
    resolved: list[str] = []
    for index, item in enumerate(specs):
        column = resolve_column_name(df, item, f"value_columns[{index}]", job)
        if column in coordinate_columns:
            raise ValueError(f"value_columns must not include coordinate column: {column}")
        if column in resolved:
            raise ValueError(f"value_columns contains duplicate column: {column}")
        resolved.append(column)
    return resolved


def resolve_all_value_columns(df: pd.DataFrame, job: dict[str, Any], x_col: str, y_col: str) -> list[str]:
    spec = job.get("value_columns", "all_numeric")
    coordinate_columns = {x_col, y_col}
    if spec == "all_numeric":
        return [column for column in df.columns if column not in coordinate_columns and is_numeric_like(df[column])]
    if isinstance(spec, list):
        return resolve_value_column_list(df, spec, job, coordinate_columns)
    raise ValueError("value_columns must be 'all_numeric' or a list of column selectors")


def is_numeric_like(series: pd.Series) -> bool:
    return pd.to_numeric(series, errors="coerce").notna().any()


def interpolate_value_column(
    job: dict[str, Any],
    source: Path,
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    value_col: str,
) -> tuple[pd.DataFrame, Path]:
    implementation_root, LoadedDataset, run_interpolation = load_existing_interpolator(job)
    points = pd.DataFrame(
        {
            "x": pd.to_numeric(df[x_col], errors="coerce"),
            "y": pd.to_numeric(df[y_col], errors="coerce"),
            "value": pd.to_numeric(df[value_col], errors="coerce"),
        }
    ).dropna(subset=["x", "y", "value"]).reset_index(drop=True)
    if points.empty:
        raise ValueError(f"column has no numeric interpolation rows: {value_col}")
    dataset = LoadedDataset(
        source_path=source.resolve(),
        source_sheet=None,
        raw_frame=df,
        points_frame=points,
        coordinate_mode="custom",
        x_field=x_col,
        y_field=y_col,
        value_field=value_col,
        summary={"row_count": int(len(points))},
    )
    result = run_interpolation(str(job.get("method", "cubic")), dataset, **dict(job.get("parameters", {})))
    return result.grid_frame[["x", "y", "value"]].copy(), implementation_root


def write_output(df: pd.DataFrame, job: dict[str, Any]) -> Path:
    output = resolve_path(job["output_csv"])
    input_dir = (PROJECT_ROOT / "Input").resolve()
    output_parent = output.parent.resolve()
    if input_dir == output_parent or input_dir in output_parent.parents:
        raise ValueError("output_csv must not write inside Input/")
    output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output, index=False, encoding="utf-8-sig")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Run aeromagnetic interpolation task from JSON.")
    parser.add_argument("--job", required=True, help="Path to interpolation JSON job.")
    args = parser.parse_args()
    print(json.dumps(run_job(args.job), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
