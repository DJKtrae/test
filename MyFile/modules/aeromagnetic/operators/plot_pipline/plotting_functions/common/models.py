from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class LoadedDataset:
    source_path: Path
    source_sheet: str | int | None
    raw_frame: pd.DataFrame
    points_frame: pd.DataFrame
    coordinate_mode: str
    x_field: str
    y_field: str
    value_field: str
    summary: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DataRunArtifacts:
    run_params: dict[str, Any]
    standardized_frame: pd.DataFrame
    extracted_points: pd.DataFrame
    extracted_values: pd.DataFrame
    column_report: pd.DataFrame
    statistics: pd.DataFrame


@dataclass(frozen=True)
class GridResult:
    method: str
    points_frame: pd.DataFrame
    grid_frame: pd.DataFrame
    metadata: dict[str, Any] = field(default_factory=dict)
    output_path: Path | None = None


@dataclass(frozen=True)
class LevelResult:
    method: str
    levels_frame: pd.DataFrame
    metadata: dict[str, Any] = field(default_factory=dict)
    output_path: Path | None = None


@dataclass(frozen=True)
class PlotResult:
    task_name: str
    image_path: Path
    metadata: dict[str, Any] = field(default_factory=dict)
