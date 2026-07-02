from __future__ import annotations

from pathlib import Path

import pandas as pd

from plotting_functions.common.readers import read_tables
from plotting_functions.common.values import clean_value

from plotting_functions.data.header_mapping import detect_coordinate_mode, resolve_requested_column, standardize_dataframe_headers

from .models import LoadedDataset


class _ImportOptionsAdapter:
    def __init__(self, excel_sheet: str | int | None = None) -> None:
        self.excel_sheet = excel_sheet
        self.encoding = None


def load_dataset_from_frame(
    frame: pd.DataFrame,
    *,
    value_field: str,
    x_field: str | None = None,
    y_field: str | None = None,
    coordinate_mode: str = "auto",
    source_path: str | Path | None = None,
    source_sheet: str | int | None = None,
) -> LoadedDataset:
    standardized_frame, matches = standardize_dataframe_headers(frame)

    resolved_value_field = resolve_requested_column(standardized_frame.columns, value_field)
    if x_field is not None and y_field is not None:
        resolved_x_field = resolve_requested_column(standardized_frame.columns, x_field)
        resolved_y_field = resolve_requested_column(standardized_frame.columns, y_field)
        resolved_mode = str(coordinate_mode or "auto").strip().lower()
        if resolved_mode == "auto":
            if {resolved_x_field, resolved_y_field} == {"longitude", "latitude"}:
                resolved_mode = "geographic"
            elif {resolved_x_field, resolved_y_field} == {"x_coord", "y_coord"}:
                resolved_mode = "projected"
            else:
                resolved_mode = "custom"
    else:
        resolved_mode, resolved_x_field, resolved_y_field = detect_coordinate_mode(standardized_frame, coordinate_mode)

    points = pd.DataFrame(index=standardized_frame.index)
    points["source_file"] = str(Path(source_path).resolve()) if source_path is not None else "<memory>"
    points["source_sheet"] = source_sheet
    points["source_row"] = standardized_frame.index.astype(int) + 2
    for column_name in ["sequence_no", "sample_id", "x_coord", "y_coord", "longitude", "latitude", "elevation"]:
        if column_name in standardized_frame.columns:
            points[column_name] = standardized_frame[column_name]

    points["x"] = standardized_frame[resolved_x_field].map(lambda value: clean_value(value)[0]).astype("float64")
    points["y"] = standardized_frame[resolved_y_field].map(lambda value: clean_value(value)[0]).astype("float64")
    points["value"] = standardized_frame[resolved_value_field].map(lambda value: clean_value(value)[0]).astype("float64")
    points = points.dropna(subset=["x", "y", "value"]).reset_index(drop=True)

    return LoadedDataset(
        source_path=Path(source_path).resolve() if source_path is not None else Path("<memory>"),
        source_sheet=source_sheet,
        raw_frame=standardized_frame,
        points_frame=points,
        coordinate_mode=resolved_mode,
        x_field=resolved_x_field,
        y_field=resolved_y_field,
        value_field=resolved_value_field,
        summary={
            "row_count": int(len(points)),
            "sheet": source_sheet,
            "header_matches": [
                {
                    "original_header": match.original_header,
                    "normalized_header": match.normalized_header,
                    "standard_header": match.standard_header,
                    "confidence": round(match.confidence, 4),
                }
                for match in matches
            ],
        },
    )


def load_dataset_from_file(
    input_path: str | Path,
    *,
    value_field: str,
    x_field: str,
    y_field: str,
    excel_sheet: str | int | None = 0,
    coordinate_mode: str = "projected",
) -> LoadedDataset:
    file_path = Path(input_path).resolve()
    options = _ImportOptionsAdapter(excel_sheet=excel_sheet)
    tables = list(read_tables(file_path, options))
    if not tables:
        raise ValueError(f"No readable tables found in: {file_path}")

    frame, report = tables[0]
    return load_dataset_from_frame(
        frame,
        value_field=value_field,
        x_field=x_field,
        y_field=y_field,
        coordinate_mode=coordinate_mode,
        source_path=file_path,
        source_sheet=report.get("sheet"),
    )
