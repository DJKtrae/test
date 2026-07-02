from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest


def test_filtering_script_runs_json_job(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.filtering.run_from_json import run_job

    input_csv = tmp_path / "input.csv"
    output_csv = tmp_path / "output.csv"
    job_json = tmp_path / "filter.json"
    pd.DataFrame({"value": [1.0, 100.0, 2.0, 3.0, 4.0]}).to_csv(input_csv, index=False)
    job_json.write_text(
        json.dumps(
            {
                "input": {"path": str(input_csv), "value_column": "value"},
                "output": {"path": str(output_csv)},
                "steps": [
                    {
                        "category": "cleaning",
                        "method": "median",
                        "options": {"kernel_size": 3},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    summary = run_job(job_json)

    assert summary["status"] == "success"
    assert summary["tool"] == "filtering"
    assert summary["output"] == str(output_csv)
    assert output_csv.exists()


def test_filtering_script_filters_custom_value_columns(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.filtering.run_from_json import run_job

    input_csv = tmp_path / "input.csv"
    output_csv = tmp_path / "output.csv"
    job_json = tmp_path / "filter.json"
    pd.DataFrame(
        {
            "x": [0, 1, 2, 3, 4],
            "mag_a": [1.0, 100.0, 2.0, 3.0, 4.0],
            "mag_b": [10.0, 20.0, 999.0, 40.0, 50.0],
            "label": ["a", "b", "c", "d", "e"],
        }
    ).to_csv(input_csv, index=False)
    job_json.write_text(
        json.dumps(
            {
                "mode": "custom",
                "input": {
                    "path": str(input_csv),
                    "data_kind": "series",
                    "value_columns": ["mag_a", "mag_b"],
                },
                "output": {"path": str(output_csv)},
                "steps": [{"category": "cleaning", "method": "median", "options": {"kernel_size": 3}}],
            }
        ),
        encoding="utf-8",
    )

    summary = run_job(job_json)
    output = pd.read_csv(output_csv)

    assert summary["status"] == "success"
    assert summary["filtered_columns"] == ["mag_a", "mag_b"]
    assert output["label"].tolist() == ["a", "b", "c", "d", "e"]
    assert output.loc[1, "mag_a"] == 2.0
    assert output.loc[2, "mag_b"] == 40.0


def test_filtering_script_filters_all_numeric_non_coordinate_columns(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.filtering.run_from_json import run_job

    input_csv = tmp_path / "input.csv"
    output_csv = tmp_path / "output.csv"
    job_json = tmp_path / "filter.json"
    pd.DataFrame(
        {
            "x": [0, 1, 2, 3, 4],
            "y": [5, 5, 5, 5, 5],
            "mag_a": [1.0, 100.0, 2.0, 3.0, 4.0],
            "mag_b": [10.0, 20.0, 999.0, 40.0, 50.0],
            "label": ["a", "b", "c", "d", "e"],
        }
    ).to_csv(input_csv, index=False)
    job_json.write_text(
        json.dumps(
            {
                "mode": "all",
                "input": {
                    "path": str(input_csv),
                    "data_kind": "series",
                    "columns": {"x": "x", "y": "y"},
                    "value_columns": "all_numeric",
                },
                "output": {"path": str(output_csv)},
                "steps": [{"category": "cleaning", "method": "median", "options": {"kernel_size": 3}}],
            }
        ),
        encoding="utf-8",
    )

    summary = run_job(job_json)
    output = pd.read_csv(output_csv)

    assert summary["filtered_columns"] == ["mag_a", "mag_b"]
    assert output["x"].tolist() == [0, 1, 2, 3, 4]
    assert output["y"].tolist() == [5, 5, 5, 5, 5]
    assert output.loc[1, "mag_a"] == 2.0
    assert output.loc[2, "mag_b"] == 40.0


def test_filtering_script_filters_grid_value_columns(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.filtering.run_from_json import run_job

    input_csv = tmp_path / "grid.csv"
    output_csv = tmp_path / "filtered_grid.csv"
    job_json = tmp_path / "filter_grid.json"
    pd.DataFrame(
        {
            "x": [0, 1, 2, 0, 1, 2, 0, 1, 2],
            "y": [0, 0, 0, 1, 1, 1, 2, 2, 2],
            "mag_a": [1.0, 1.0, 1.0, 1.0, 100.0, 1.0, 1.0, 1.0, 1.0],
            "mag_b": [5.0, 5.0, 5.0, 5.0, 200.0, 5.0, 5.0, 5.0, 5.0],
        }
    ).to_csv(input_csv, index=False)
    job_json.write_text(
        json.dumps(
            {
                "mode": "custom",
                "input": {
                    "path": str(input_csv),
                    "data_kind": "grid",
                    "columns": {"x": "x", "y": "y"},
                    "value_columns": ["mag_a", "mag_b"],
                },
                "output": {"path": str(output_csv)},
                "steps": [{"category": "smoothing", "method": "median_grid", "options": {"kernel_size": 3}}],
            }
        ),
        encoding="utf-8",
    )

    summary = run_job(job_json)
    output = pd.read_csv(output_csv)

    assert summary["data_kind"] == "grid"
    assert summary["filtered_columns"] == ["mag_a", "mag_b"]
    center = output[(output["x"] == 1) & (output["y"] == 1)].iloc[0]
    assert center["mag_a"] == 1.0
    assert center["mag_b"] == 5.0


def test_filtering_script_rejects_grid_method_for_series_data(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.filtering.run_from_json import run_job

    input_csv = tmp_path / "input.csv"
    output_csv = tmp_path / "output.csv"
    job_json = tmp_path / "filter.json"
    pd.DataFrame({"value": [1.0, 100.0, 2.0]}).to_csv(input_csv, index=False)
    job_json.write_text(
        json.dumps(
            {
                "mode": "single",
                "input": {"path": str(input_csv), "data_kind": "series", "value_column": "value"},
                "output": {"path": str(output_csv)},
                "steps": [{"category": "smoothing", "method": "median_grid", "options": {"kernel_size": 3}}],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="requires data_kind='grid'"):
        run_job(job_json)
