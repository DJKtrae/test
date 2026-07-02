from __future__ import annotations

from pathlib import Path


def test_interpolation_script_runs_single_column(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.interpolation.run_from_json import run_job

    input_csv = tmp_path / "points.csv"
    output_csv = tmp_path / "grid.csv"
    input_csv.write_text(
        "\n".join(
            [
                "x,y,value",
                "0,0,1",
                "1,0,2",
                "0,1,3",
                "1,1,4",
                "0.5,0.5,2.5",
            ]
        ),
        encoding="utf-8",
    )

    summary = run_job(
        {
            "task": "interpolate_grid",
            "mode": "single",
            "input_csv": str(input_csv),
            "output_csv": str(output_csv),
            "columns": {"x": "x", "y": "y"},
            "value_column": "value",
            "method": "cubic",
            "parameters": {"grid_points_x": 12, "grid_points_y": 12},
        }
    )

    assert summary["status"] == "success"
    assert summary["tool"] == "interpolation"
    assert summary["output_csv"] == str(output_csv)
    assert summary["interpolated_columns"] == ["value"]
    assert output_csv.exists()


def test_interpolation_script_runs_custom_value_columns(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.interpolation.run_from_json import run_job

    input_csv = tmp_path / "points.csv"
    output_csv = tmp_path / "grid.csv"
    input_csv.write_text(
        "\n".join(
            [
                "x,y,mag_a,mag_b,label",
                "0,0,1,10,a",
                "1,0,2,20,b",
                "0,1,3,30,c",
                "1,1,4,40,d",
                "0.5,0.5,2.5,25,e",
            ]
        ),
        encoding="utf-8",
    )

    summary = run_job(
        {
            "task": "interpolate_grid",
            "mode": "custom",
            "input_csv": str(input_csv),
            "output_csv": str(output_csv),
            "columns": {"x": "x", "y": "y"},
            "value_columns": ["mag_a", "mag_b"],
            "method": "cubic",
            "parameters": {"grid_points_x": 8, "grid_points_y": 8},
        }
    )

    assert summary["status"] == "success"
    assert summary["interpolated_columns"] == ["mag_a", "mag_b"]
    output = output_csv.read_text(encoding="utf-8-sig").splitlines()[0]
    assert output == "x,y,mag_a,mag_b"


def test_interpolation_script_runs_all_numeric_columns(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.interpolation.run_from_json import run_job

    input_csv = tmp_path / "points.csv"
    output_csv = tmp_path / "grid.csv"
    input_csv.write_text(
        "\n".join(
            [
                "x,y,mag_a,mag_b,label",
                "0,0,1,10,a",
                "1,0,2,20,b",
                "0,1,3,30,c",
                "1,1,4,40,d",
                "0.5,0.5,2.5,25,e",
            ]
        ),
        encoding="utf-8",
    )

    summary = run_job(
        {
            "task": "interpolate_grid",
            "mode": "all",
            "input_csv": str(input_csv),
            "output_csv": str(output_csv),
            "columns": {"x": "x", "y": "y"},
            "method": "cubic",
            "parameters": {"grid_points_x": 8, "grid_points_y": 8},
        }
    )

    assert summary["status"] == "success"
    assert summary["interpolated_columns"] == ["mag_a", "mag_b"]
    output = output_csv.read_text(encoding="utf-8-sig").splitlines()[0]
    assert output == "x,y,mag_a,mag_b"
