from __future__ import annotations

from pathlib import Path
from typing import Any

from plotting_functions.common.models import DataRunArtifacts, LoadedDataset
from plotting_functions.common.io import load_dataset_from_frame
from plotting_functions.data.run_from_json import run_data_job


def _build_data_job(
    input_path: str | Path,
    *,
    value: str | int,
    x: str | int | None,
    y: str | int | None,
    coordinate_mode: str,
    index_base: int,
    sheet: str | int | None,
    extract: list[Any] | None,
    write_data_tables: bool,
    output_dir: str | Path,
) -> dict[str, Any]:
    return {
        "inputs": {"path": str(Path(input_path)), "sheet": sheet},
        "options": {
            "value": value,
            "x": x,
            "y": y,
            "coordinate_mode": coordinate_mode,
            "index_base": int(index_base),
            "extract": extract,
            "write_data_tables": bool(write_data_tables),
        },
        "outputs": {"dir": str(Path(output_dir))},
    }


def extract_extracted_values_from_standardized_data(
    input_path: str | Path,
    *,
    value: str | int,
    x: str | int | None = None,
    y: str | int | None = None,
    coordinate_mode: str = "auto",
    index_base: int = 1,
    sheet: str | int | None = 0,
    extract: list[Any] | None = None,
    write_data_tables: bool = False,
    output_dir: str | Path,
) -> DataRunArtifacts:
    return run_data_job(
        _build_data_job(
            input_path,
            value=value,
            x=x,
            y=y,
            coordinate_mode=coordinate_mode,
            index_base=index_base,
            sheet=sheet,
            extract=extract,
            write_data_tables=write_data_tables,
            output_dir=output_dir,
        )
    )


def prepare_plotting_dataset_from_raw_input_table(
    input_path: str | Path,
    *,
    value: str | int,
    x: str | int | None = None,
    y: str | int | None = None,
    coordinate_mode: str = "auto",
    index_base: int = 1,
    sheet: str | int | None = 0,
    output_dir: str | Path,
) -> LoadedDataset:
    artifacts = extract_extracted_values_from_standardized_data(
        input_path,
        value=value,
        x=x,
        y=y,
        coordinate_mode=coordinate_mode,
        index_base=index_base,
        sheet=sheet,
        output_dir=output_dir,
    )
    return load_dataset_from_frame(
        artifacts.extracted_values,
        value_field="value",
        x_field="x",
        y_field="y",
        coordinate_mode="custom",
        source_path=input_path,
        source_sheet=sheet,
    )
