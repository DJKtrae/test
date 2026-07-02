from __future__ import annotations

from pathlib import Path


def _write_batch(path: Path, rows: list[tuple[float, float, float, float]]) -> None:
    lines = ["/Date,Time, Latitude, Longitude,X,Y,Mag0,"]
    for index, (lat, lon, x, y) in enumerate(rows, start=1):
        lines.append(f"20251022,0155{index:02d}.00, {lat},{lon},{x:012.2f},{y:011.2f},48000.{index},")
    path.write_text("\n".join(lines), encoding="utf-8")


def test_plotting_script_runs_data_extract(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "points.csv"
    output_dir = tmp_path / "extract"
    source.write_text("x,y,value\n0,0,1\n1,0,2\n0,1,3", encoding="utf-8")

    summary = run_job(
        {
            "task": "data_extract",
            "inputs": {"path": str(source), "sheet": 0},
            "options": {
                "coordinate_mode": "custom",
                "index_base": 1,
                "x": "x",
                "y": "y",
                "value": "value",
            },
            "outputs": {"dir": str(output_dir)},
        }
    )

    assert summary["status"] == "success"
    assert summary["tool"] == "plotting"
    assert summary["task"] == "data_extract"
    assert (output_dir / "extracted_values.csv").exists()


def test_plotting_script_runs_multi_batch_scatter(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    input_dir = tmp_path / "original_data"
    input_dir.mkdir()
    _write_batch(input_dir / "flight-1.txt", [(28.1, 119.1, 315000.0, 476000.0)])
    _write_batch(input_dir / "flight-2.txt", [(28.2, 119.2, 315001.0, 476001.0)])

    summary = run_job(
        {
            "task": "plot_multi_batch_scatter",
            "inputs": {"data_dir": str(input_dir), "glob": "*.txt"},
            "outputs": {
                "png": str(tmp_path / "out" / "multi_batch.png"),
                "summary_json": str(tmp_path / "out" / "multi_batch.summary.json"),
            },
            "options": {
                "coordinate_mode": "projected",
                "x_col": "X",
                "y_col": "Y",
                "image_formats": ["png"],
            },
        }
    )

    assert summary["status"] == "success"
    assert summary["tool"] == "plotting"
    assert summary["task"] == "plot_multi_batch_scatter"
    assert summary["plot"]["plot"]["batch_count"] == 2
    assert Path(summary["plot"]["outputs"]["png"]).exists()


def test_pipeline_sample_scatter_honors_declared_image_outputs(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "standardized.csv"
    source.write_text(
        "x,y,value\n0,0,1\n1,0,2\n0,1,3\n1,1,4",
        encoding="utf-8",
    )
    png_path = tmp_path / "declared" / "sample_requested.png"
    svg_path = tmp_path / "declared" / "sample_requested.svg"

    summary = run_job(
        {
            "task": "plot_original_sample_scatter",
            "inputs": {"path": str(source), "sheet": 0},
            "outputs": {"png": str(png_path), "svg": str(svg_path)},
            "options": {
                "coordinate_mode": "custom",
                "x_field": "x",
                "y_field": "y",
                "value_field": "value",
                "fill_level_count": 4,
                "fill_colormap": "magnetic_diverging",
            },
        }
    )

    image_paths = summary["plot"]["metadata"]["image_paths"]
    assert summary["status"] == "success"
    assert Path(image_paths["png"]) == png_path
    assert Path(image_paths["svg"]) == svg_path
    assert png_path.exists()
    assert svg_path.exists()
    assert summary["plot"]["metadata"]["fill_colormap"] == "magnetic_diverging"


def test_pipeline_track_scatter_honors_declared_image_outputs(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "standardized.csv"
    source.write_text(
        "x_coord,y_coord,value\n315000,476000,48001\n315010,476020,48002\n315020,476040,48003",
        encoding="utf-8",
    )
    png_path = tmp_path / "declared" / "track_requested.png"
    svg_path = tmp_path / "declared" / "track_requested.svg"

    summary = run_job(
        {
            "task": "plot_track_scatter",
            "inputs": {"path": str(source), "sheet": 0},
            "outputs": {"png": str(png_path), "svg": str(svg_path)},
            "options": {
                "coordinate_mode": "projected",
                "x_field": "x_coord",
                "y_field": "y_coord",
                "value_field": "value",
            },
        }
    )

    image_paths = summary["plot"]["metadata"]["image_paths"]
    assert summary["status"] == "success"
    assert Path(image_paths["png"]) == png_path
    assert Path(image_paths["svg"]) == svg_path
    assert png_path.exists()
    assert svg_path.exists()


def test_track_scatter_supports_final_map_elements_and_text(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "standardized.csv"
    source.write_text(
        "x_coord,y_coord,value\n315000,476000,48001\n315010,476020,48002\n315020,476040,48003",
        encoding="utf-8",
    )

    summary = run_job(
        {
            "task": "plot_track_scatter",
            "inputs": {"path": str(source), "sheet": 0},
            "outputs": {"png": str(tmp_path / "track_final.png")},
            "options": {
                "coordinate_mode": "projected",
                "x_field": "x_coord",
                "y_field": "y_coord",
                "value_field": "value",
                "text": {
                    "font_family": "Noto Sans CJK SC",
                    "title": {"fontsize": 13},
                    "axis_label": {"fontsize": 11},
                    "tick": {"fontsize": 9},
                    "scale_bar": {"fontsize": 8},
                    "north_arrow": {"fontsize": 10},
                    "notes": {"fontsize": 7},
                },
                "map_elements": {
                    "frame": {"enabled": True},
                    "coordinate_grid": {"enabled": True, "tick_count": 3},
                    "scale_bar": {
                        "enabled": True,
                        "length": 10,
                        "unit": "m",
                        "label": "10 m",
                        "linewidth": 5,
                        "tick_linewidth": 2,
                        "tick_height_fraction": 0.03,
                    },
                    "north_arrow": {"enabled": True},
                    "notes": {"enabled": True, "text": "测试制图说明"},
                },
            },
        }
    )

    metadata = summary["plot"]["metadata"]
    assert summary["status"] == "success"
    assert Path(summary["plot"]["image_path"]).exists()
    assert metadata["map_frame"] is True
    assert metadata["coordinate_grid"] is True
    assert metadata["scale_bar"] is True
    assert metadata["north_arrow"] is True
    assert metadata["map_notes"] is True
    assert metadata["text"]["scale_bar_fontsize"] == 8
    assert metadata["text"]["north_arrow_fontsize"] == 10
    assert metadata["text"]["notes_fontsize"] == 7
    assert metadata["scale_bar_style"]["linewidth"] == 5
    assert metadata["scale_bar_style"]["tick_linewidth"] == 2
    assert metadata["scale_bar_style"]["tick_height_fraction"] == 0.03


def test_multi_series_line_job_writes_html_with_text_settings(tmp_path: Path) -> None:
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "line_multi.csv"
    source.write_text(
        "x,Mag0,MagF0\n0,10,12\n1,11,13\n2,13,12\n3,12,14\n",
        encoding="utf-8",
    )
    html_path = tmp_path / "line_multi.html"

    summary = run_job(
        {
            "task": "plot_line",
            "inputs": {"csv": str(source)},
            "outputs": {"png": str(tmp_path / "line_multi.png"), "html": str(html_path)},
            "options": {
                "x_col": "x",
                "y_cols": ["Mag0", "MagF0"],
                "title": "多层折线",
                "xlabel": "距离",
                "ylabel": "磁场",
                "line_width": 0.7,
                "marker": "none",
                "legend": {"enabled": True},
                "text": {
                    "font_family": "Noto Sans CJK SC",
                    "title": {"fontsize": 15},
                    "axis_label": {"fontsize": 12},
                    "tick": {"fontsize": 9},
                    "legend": {"fontsize": 8},
                },
                "image_formats": ["png"],
            },
        }
    )

    metadata = summary["plot"]["plot"]
    assert summary["status"] == "success"
    assert Path(metadata["html_path"]) == html_path
    assert html_path.exists()
    html_text = html_path.read_text(encoding="utf-8")
    assert "Plotly.newPlot" in html_text
    assert "Mag0" in html_text
    assert "MagF0" in html_text
    assert "Noto Sans CJK SC" in html_text
    assert metadata["series_count"] == 2
    assert metadata["text"]["title_fontsize"] == 15


def test_scale_bar_rejects_legacy_height_fraction(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "standardized.csv"
    source.write_text(
        "x_coord,y_coord,value\n315000,476000,48001\n315010,476020,48002\n315020,476040,48003",
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as exc_info:
        run_job(
            {
                "task": "plot_track_scatter",
                "inputs": {"path": str(source), "sheet": 0},
                "outputs": {"png": str(tmp_path / "track.png")},
                "options": {
                    "coordinate_mode": "projected",
                    "x_field": "x_coord",
                    "y_field": "y_coord",
                    "value_field": "value",
                    "map_elements": {
                        "scale_bar": {
                            "enabled": True,
                            "length": 10,
                            "height_fraction": 0.03,
                        }
                    },
                },
            }
        )

    assert "tick_height_fraction" in str(exc_info.value)
    assert "height_fraction" in str(exc_info.value)


def test_plot_job_rejects_legacy_font_options(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "line.csv"
    source.write_text("x,value\n0,1\n1,2\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        run_job(
            {
                "task": "plot_line",
                "inputs": {"csv": str(source)},
                "outputs": {"png": str(tmp_path / "line.png")},
                "options": {"x_col": "x", "y_col": "value", "font_size": 10},
            }
        )

    message = str(exc_info.value)
    assert "job.options.text" in message
    assert "font_size" in message


def test_contour_job_rejects_minor_contour_options(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "grid.csv"
    source.write_text(
        "x,y,value\n"
        "0,0,1\n0,1,2\n0,2,3\n"
        "1,0,2\n1,1,3\n1,2,4\n"
        "2,0,3\n2,1,4\n2,2,5\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as exc_info:
        run_job(
            {
                "task": "plot_contour_map",
                "inputs": {"grid_csv": str(source)},
                "outputs": {"png": str(tmp_path / "contour.png")},
                "options": {
                    "x_col": "x",
                    "y_col": "y",
                    "value_col": "value",
                    "fill_levels": {"method": "cumulative_freq", "level_count": 4},
                    "contour_lines": {
                        "values": [2.0, 4.0],
                        "minor_values": [1.5, 2.5, 3.5],
                        "show_minor": True,
                        "minor_width": 0.1,
                    },
                },
            }
        )

    assert "unsupported contour_lines keys" in str(exc_info.value)


def test_contour_job_rejects_fill_level_aliases(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "grid.csv"
    source.write_text(
        "x,y,value\n"
        "0,0,1\n0,1,2\n0,2,3\n"
        "1,0,2\n1,1,3\n1,2,4\n"
        "2,0,3\n2,1,4\n2,2,5\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as exc_info:
        run_job(
            {
                "task": "plot_contour_map",
                "inputs": {"grid_csv": str(source)},
                "outputs": {"png": str(tmp_path / "contour.png")},
                "options": {
                    "fill_levels": {"method": "manual", "values": [1, 2, 3], "preset": "viridis"},
                },
            }
        )

    message = str(exc_info.value)
    assert "unsupported fill_levels keys" in message
    assert "values" in message
    assert "preset" in message


def test_line_job_rejects_input_aliases(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "line.csv"
    source.write_text("x,value\n0,1\n1,2\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        run_job(
            {
                "task": "plot_line",
                "inputs": {"path": str(source)},
                "outputs": {"png": str(tmp_path / "line.png")},
                "options": {"x_col": "x", "y_col": "value"},
            }
        )

    assert "plot_line uses job.inputs.csv only" in str(exc_info.value)


def test_plot_job_rejects_output_format_aliases(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "line.csv"
    source.write_text("x,value\n0,1\n1,2\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        run_job(
            {
                "task": "plot_line",
                "inputs": {"csv": str(source)},
                "outputs": {"png": str(tmp_path / "line.png"), "svg": str(tmp_path / "line.svg")},
                "options": {"x_col": "x", "y_col": "value"},
            }
    )

    assert "job.options.image_formats" in str(exc_info.value)


def test_line_job_rejects_legacy_smooth_alias(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "line.csv"
    source.write_text("x,value\n0,1\n1,2\n", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        run_job(
            {
                "task": "plot_line",
                "inputs": {"csv": str(source)},
                "outputs": {"png": str(tmp_path / "line.png")},
                "options": {"x_col": "x", "y_col": "value", "line_mode": "curve"},
            }
        )

    message = str(exc_info.value)
    assert "job.options.smooth" in message
    assert "line_mode" in message


def test_missing_requested_column_lists_available_columns(tmp_path: Path) -> None:
    import pytest

    from modules.aeromagnetic.tools.plotting.run_from_json import run_job

    source = tmp_path / "preprocessing_data.csv"
    source.write_text(
        "x,y,Mag0,MagF0,MagComp0,MagCompFilter0\n0,0,48000,48001,48002,48003",
        encoding="utf-8",
    )

    with pytest.raises(KeyError) as exc_info:
        run_job(
            {
                "task": "plot_original_sample_scatter",
                "inputs": {"path": str(source), "sheet": 0},
                "outputs": {"png": str(tmp_path / "out.png")},
                "options": {
                    "coordinate_mode": "custom",
                    "x_field": "x",
                    "y_field": "y",
                    "value_field": "plot_value",
                },
            }
        )

    message = str(exc_info.value)
    assert "Requested column not found: plot_value" in message
    assert "Mag0" in message
    assert "MagCompFilter0" in message


def test_original_sample_plotting_links_filtered_and_interpolated_outputs(tmp_path: Path) -> None:
    import json

    from modules.aeromagnetic.tools.filtering.run_from_json import run_job as run_filter_job
    from modules.aeromagnetic.tools.interpolation.run_from_json import run_job as run_interpolation_job
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job as run_plot_job

    source = tmp_path / "raw_points.csv"
    source.write_text(
        "x,y,plot_value\n"
        "0,0,10\n0,1,12\n0,2,13\n"
        "1,0,11\n1,1,50\n1,2,14\n"
        "2,0,12\n2,1,13\n2,2,15\n",
        encoding="utf-8",
    )

    filtered_csv = tmp_path / "filtered" / "points_filtered.csv"
    filter_job = tmp_path / "filter.json"
    filter_job.write_text(
        json.dumps(
            {
                "mode": "single",
                "input": {
                    "path": str(source),
                    "data_kind": "series",
                    "value_column": "plot_value",
                },
                "output": {"path": str(filtered_csv)},
                "steps": [{"category": "cleaning", "method": "median", "options": {"kernel_size": 3}}],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    filter_summary = run_filter_job(filter_job)
    assert filter_summary["status"] == "success"
    assert filtered_csv.exists()

    sample_summary = run_plot_job(
        {
            "task": "plot_original_sample_scatter",
            "inputs": {"path": str(filtered_csv), "sheet": 0},
            "outputs": {"png": str(tmp_path / "plots" / "filtered_sample.png")},
            "options": {
                "coordinate_mode": "custom",
                "x_field": "x",
                "y_field": "y",
                "value_field": "plot_value",
                "fill_level_count": 5,
                "image_formats": ["png"],
            },
        }
    )
    assert sample_summary["status"] == "success"
    assert Path(sample_summary["plot"]["image_path"]).exists()

    grid_csv = tmp_path / "interpolation" / "points_grid.csv"
    interpolation_summary = run_interpolation_job(
        {
            "task": "interpolate_grid",
            "mode": "single",
            "input_csv": str(filtered_csv),
            "output_csv": str(grid_csv),
            "columns": {"x": "x", "y": "y"},
            "value_column": "plot_value",
            "method": "idw",
            "parameters": {"grid_points_x": 8, "grid_points_y": 8},
        }
    )
    assert interpolation_summary["status"] == "success"
    assert grid_csv.exists()

    contour_summary = run_plot_job(
        {
            "task": "plot_contour_map",
            "inputs": {"grid_csv": str(grid_csv)},
            "outputs": {"png": str(tmp_path / "plots" / "interpolated_contour.png")},
            "options": {
                "x_col": "x",
                "y_col": "y",
                "value_col": "plot_value",
                "fill_levels": {"method": "cumulative_freq", "level_count": 5},
                "contour_lines": {"values": None, "highlight_values": None},
                "legend": {"enabled": False},
                "image_formats": ["png"],
            },
        }
    )
    assert contour_summary["status"] == "success"
    assert Path(contour_summary["plot"]["plot"]["image_paths"]["png"]).exists()
