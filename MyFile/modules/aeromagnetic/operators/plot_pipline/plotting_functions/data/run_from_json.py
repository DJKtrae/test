from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from plotting_functions.common.io import load_dataset_from_file, load_dataset_from_frame
from plotting_functions.common.models import DataRunArtifacts
from plotting_functions.common.outputs import ensure_output_dir
from plotting_functions.data.data_basic_statistics import data_basic_statistics
from plotting_functions.data.header_mapping import resolve_requested_column, standardize_dataframe_headers_with_report
from plotting_functions.common.readers import read_tables


def run_data_job(job: dict[str, Any]) -> DataRunArtifacts:
    inputs = job.get("inputs") or {}
    options = job.get("options") or {}
    outputs = job.get("outputs") or {}

    input_path = inputs.get("path")
    if not input_path:
        raise ValueError("job.inputs.path is required")

    input_path = str(Path(input_path))

    sheet = inputs.get("sheet", 0)
    value = options.get("value")
    if value is None:
        raise ValueError("job.options.value is required")

    coordinate_mode = options.get("coordinate_mode", "auto")
    index_base = int(options.get("index_base", 1))
    if index_base not in (0, 1):
        raise ValueError("job.options.index_base must be 0 or 1")
    x = options.get("x")
    y = options.get("y")
    extract = options.get("extract")
    write_data_tables = bool(options.get("write_data_tables", False))

    output_dir = outputs.get("dir")
    if not output_dir:
        raise ValueError("job.outputs.dir is required")
    out_dir = ensure_output_dir(output_dir)

    run_params = {
        "inputs": {"path": str(Path(input_path)), "sheet": sheet},
        "options": {
            "coordinate_mode": coordinate_mode,
            "index_base": index_base,
            "x": x,
            "y": y,
            "value": value,
            "extract": extract,
            "write_data_tables": write_data_tables,
        },
        "outputs": {"dir": str(out_dir)},
    }
    if write_data_tables:
        (out_dir / "run_params.json").write_text(json.dumps(run_params, ensure_ascii=False, indent=2), encoding="utf-8")

    # Read first table
    class _Opt:
        def __init__(self, excel_sheet):
            self.excel_sheet = excel_sheet
            self.encoding = None

    file_path = Path(input_path)
    if not file_path.is_absolute():
        file_path = (Path.cwd() / file_path).resolve()
    tables = list(read_tables(file_path, _Opt(sheet)))
    if not tables:
        raise ValueError(f"No readable tables found: {file_path}")
    frame, report = tables[0]

    standardized_frame, column_report = standardize_dataframe_headers_with_report(frame)
    if write_data_tables:
        column_report.to_csv(out_dir / "column_report.csv", index=False, encoding="utf-8-sig")
        output_columns = build_output_column_index_table(standardized_frame)
        output_columns.to_csv(out_dir / "output_columns.csv", index=False, encoding="utf-8-sig")
        build_output_column_map(column_report, output_columns).to_csv(out_dir / "output_column_map.csv", index=False, encoding="utf-8-sig")
        standardized_frame.to_csv(out_dir / "standardized_table.csv", index=False, encoding="utf-8-sig")

    # Build dataset (supports x/y by name or by index)
    # Resolve x/y/value either from selectors or from auto detection.
    resolved_value = _resolve_selector(standardized_frame, value, index_base=index_base)
    resolved_x = _resolve_selector(standardized_frame, x, index_base=index_base) if x is not None else None
    resolved_y = _resolve_selector(standardized_frame, y, index_base=index_base) if y is not None else None

    dataset = load_dataset_from_frame(
        standardized_frame,
        value_field=resolved_value,
        x_field=resolved_x,
        y_field=resolved_y,
        coordinate_mode=coordinate_mode,
        source_path=file_path,
        source_sheet=report.get("sheet"),
    )

    extracted_points = dataset.points_frame.copy()
    if write_data_tables:
        extracted_points.to_csv(out_dir / "extracted_points.csv", index=False, encoding="utf-8-sig")

    extracted_values = extracted_points.loc[:, [col for col in ["x", "y", "value"] if col in extracted_points.columns]].copy()
    extracted_values.to_csv(out_dir / "extracted_values.csv", index=False, encoding="utf-8-sig")

    stats = data_basic_statistics(dataset, output_dir=out_dir if write_data_tables else None)

    # Optional extra extracted columns
    if extract and write_data_tables:
        extracted_extra = _extract_columns_by_selectors(standardized_frame, extract, index_base=index_base)
        extracted_extra.to_csv(out_dir / "extracted_table.csv", index=False, encoding="utf-8-sig")
    else:
        extracted_extra = pd.DataFrame()

    return DataRunArtifacts(
        run_params=run_params,
        standardized_frame=standardized_frame,
        extracted_points=extracted_points,
        extracted_values=extracted_values,
        column_report=column_report,
        statistics=stats,
    )


def build_output_column_index_table(frame: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for index, col in enumerate(frame.columns, start=1):
        rows.append({"output_index": index, "output_header": str(col)})
    return pd.DataFrame(rows)


def build_output_column_map(column_report: pd.DataFrame, output_columns: pd.DataFrame) -> pd.DataFrame:
    if column_report.empty or output_columns.empty:
        return pd.DataFrame(columns=["output_index", "output_header", "source_index", "source_original_header"])
    merged = output_columns.merge(
        column_report.loc[:, ["source_index", "source_original_header", "final_header"]],
        left_on="output_header",
        right_on="final_header",
        how="left",
    )
    return merged.loc[:, ["output_index", "output_header", "source_index", "source_original_header"]]


def load_job_json(path: str | Path) -> dict[str, Any]:
    file_path = Path(path).resolve()
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return json.loads(file_path.read_text(encoding=encoding))
        except Exception:
            continue
    return json.loads(file_path.read_text())


def _resolve_selector(frame: pd.DataFrame, selector: Any, *, index_base: int) -> str:
    if selector is None:
        raise ValueError("Column selector cannot be None")
    # index selector
    if isinstance(selector, int):
        return str(frame.columns[_resolve_index(selector, len(frame.columns), index_base=index_base)])
    text = str(selector).strip()
    if text.lstrip("-").isdigit():
        return str(frame.columns[_resolve_index(int(text), len(frame.columns), index_base=index_base)])
    # name selector
    return resolve_requested_column(frame.columns, text)


def _extract_columns_by_selectors(frame: pd.DataFrame, selectors: list[Any], *, index_base: int) -> pd.DataFrame:
    cols: list[str] = []
    for item in selectors:
        cols.append(_resolve_selector(frame, item, index_base=index_base))
    deduped = []
    seen = set()
    for col in cols:
        if col not in seen:
            deduped.append(col)
            seen.add(col)
    extracted = frame.loc[:, deduped].copy()
    # include original index for traceability
    extracted.insert(0, "input_row", extracted.index.astype(int) + 2)
    return extracted


def _resolve_index(value: int, column_count: int, *, index_base: int) -> int:
    if value == 0 and index_base == 1:
        raise ValueError("Column index 0 is invalid when index_base=1. Use 1..N or negative indices.")
    if value > 0 and index_base == 1:
        idx = value - 1
    else:
        idx = value
    if idx >= column_count or idx < -column_count:
        raise IndexError(f"Column index out of range: {value} (resolved {idx}) for {column_count} columns")
    return idx
