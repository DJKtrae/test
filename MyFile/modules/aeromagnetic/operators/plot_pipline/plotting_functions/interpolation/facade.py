from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from plotting_functions.common.io import load_dataset_from_file
from plotting_functions.common.models import GridResult, LoadedDataset
from plotting_functions.interpolation import run_interpolation


def generate_contour_surface_from_extracted_values(
    input_path: str | Path,
    *,
    method: str = "cubic",
    x_field: str = "x",
    y_field: str = "y",
    value_field: str = "value",
    coordinate_mode: str = "custom",
    excel_sheet: str | int | None = 0,
    output_path: str | Path | None = None,
    **interpolation_kwargs: Any,
) -> GridResult:
    dataset = load_dataset_from_file(
        input_path,
        value_field=value_field,
        x_field=x_field,
        y_field=y_field,
        excel_sheet=excel_sheet,
        coordinate_mode=coordinate_mode,
    )
    return run_interpolation(method, dataset, output_path=output_path, **interpolation_kwargs)


def generate_interpolation_result_from_point_samples(
    dataset: LoadedDataset,
    *,
    method: str = "cubic",
    output_path: str | Path | None = None,
    **interpolation_kwargs: Any,
) -> GridResult:
    return run_interpolation(method, dataset, output_path=output_path, **interpolation_kwargs)
