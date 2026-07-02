from __future__ import annotations

from pathlib import Path

from plotting_functions.common.io import load_dataset_from_file
from plotting_functions.common.models import LoadedDataset


def load_data(
    input_path: str | Path,
    *,
    value_field: str,
    x_field: str,
    y_field: str,
    excel_sheet: str | int | None = 0,
    coordinate_mode: str = "projected",
) -> LoadedDataset:
    return load_dataset_from_file(
        input_path,
        value_field=value_field,
        x_field=x_field,
        y_field=y_field,
        excel_sheet=excel_sheet,
        coordinate_mode=coordinate_mode,
    )
