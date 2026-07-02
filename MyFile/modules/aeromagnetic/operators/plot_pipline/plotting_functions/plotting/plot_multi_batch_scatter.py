from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib.pyplot as plt
import pandas as pd

from plotting_functions.common.models import PlotResult
from plotting_functions.common.plot_fonts import setup_chinese_font
from plotting_functions.exporting.figure_export import export_figure


_ENCODINGS = ("utf-8-sig", "utf-8", "gb18030")
_PROJECTED_PAIRS = (("X", "Y"), ("x", "y"), ("x_coord", "y_coord"), ("UAV_X", "UAV_Y"))
_GEOGRAPHIC_PAIRS = (("Longitude", "Latitude"), ("longitude", "latitude"), ("lon", "lat"), ("经度", "纬度"))
_DEFAULT_COLORS = (
    "#1f77b4",
    "#ff7f0e",
    "#2ca02c",
    "#d62728",
    "#9467bd",
    "#8c564b",
    "#e377c2",
    "#7f7f7f",
    "#bcbd22",
    "#17becf",
    "#393b79",
    "#637939",
    "#8c6d31",
    "#843c39",
    "#7b4173",
    "#3182bd",
    "#31a354",
    "#e6550d",
)


@dataclass(frozen=True)
class BatchPoints:
    label: str
    source_path: Path
    color: str
    frame: pd.DataFrame

    @property
    def row_count(self) -> int:
        return int(len(self.frame))


def plot_multi_batch_scatter(
    data_dir: str | Path,
    output_path: str | Path,
    *,
    html_path: str | Path | None = None,
    summary_json_path: str | Path | None = None,
    file_glob: str = "*.txt",
    recursive: bool = False,
    coordinate_mode: str = "projected",
    x_col: str | None = None,
    y_col: str | None = None,
    label_from: str = "stem",
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] = (12.0, 9.0),
    dpi: int = 300,
    marker: str = "o",
    point_size: float = 8.0,
    line_width: float = 0.8,
    alpha: float = 0.82,
    connect_points: bool = True,
    show_grid: bool = True,
    equal_aspect: bool = True,
    max_points_per_batch: int | None = None,
    colors: Sequence[str] | None = None,
    font_size: float | None = None,
    image_formats: Iterable[str] | None = None,
) -> PlotResult:
    base_dir = Path(data_dir).resolve()
    if not base_dir.exists():
        raise ValueError(f"Input data_dir does not exist: {base_dir}")
    if not base_dir.is_dir():
        raise ValueError(f"Input data_dir must be a directory: {base_dir}")

    resolved_x_col, resolved_y_col, resolved_mode = _resolve_coordinate_columns(coordinate_mode, x_col, y_col)
    files = _find_input_files(base_dir, file_glob, recursive)
    if not files:
        raise ValueError(f"No input files matched '{file_glob}' under {base_dir}")

    palette = tuple(colors or _DEFAULT_COLORS)
    batches = [
        _load_batch_points(
            path,
            label=_make_batch_label(path, base_dir, label_from),
            color=palette[index % len(palette)],
            x_col=resolved_x_col,
            y_col=resolved_y_col,
            max_points=max_points_per_batch,
        )
        for index, path in enumerate(files)
    ]
    batches = [batch for batch in batches if batch.row_count > 0]
    if not batches:
        raise ValueError("No valid coordinate rows were found in matched input files.")

    setup_chinese_font()
    fig, ax = plt.subplots(figsize=figsize)
    clipped_alpha = max(0.0, min(float(alpha), 1.0))
    for batch in batches:
        draw_style = "-" if connect_points else "None"
        ax.plot(
            batch.frame["x"],
            batch.frame["y"],
            draw_style,
            color=batch.color,
            linewidth=float(line_width),
            alpha=clipped_alpha,
            label=batch.label,
            zorder=2,
        )
        ax.scatter(
            batch.frame["x"],
            batch.frame["y"],
            s=float(point_size),
            c=batch.color,
            marker=marker,
            alpha=clipped_alpha,
            linewidths=0,
            zorder=3,
        )

    base_font = float(font_size or 10.0)
    ax.set_title(title or "Multi-batch Scatter", fontsize=base_font + 2)
    ax.set_xlabel(xlabel or resolved_x_col, fontsize=base_font)
    ax.set_ylabel(ylabel or resolved_y_col, fontsize=base_font)
    ax.tick_params(labelsize=max(base_font - 1, 1))
    if show_grid:
        ax.grid(True, which="major", linestyle="--", linewidth=0.6, color="0.35", alpha=0.45)
    if equal_aspect:
        ax.set_aspect("equal", adjustable="box")
    ax.legend(title="Batch", fontsize=max(base_font - 2, 1), title_fontsize=max(base_font - 1, 1), loc="best")
    fig.tight_layout()

    export_result = export_figure(fig, output_path, formats=image_formats, dpi=int(dpi), bbox_inches="tight")
    plt.close(fig)

    resolved_html_path = Path(html_path).resolve() if html_path else export_result.primary_path.with_suffix(".html")
    resolved_summary_path = (
        Path(summary_json_path).resolve() if summary_json_path else export_result.primary_path.with_suffix(".summary.json")
    )
    metadata = _build_metadata(
        base_dir=base_dir,
        batches=batches,
        coordinate_mode=resolved_mode,
        x_col=resolved_x_col,
        y_col=resolved_y_col,
        image_paths=export_result.paths,
        html_path=resolved_html_path,
        summary_json_path=resolved_summary_path,
    )
    _write_interactive_html(
        resolved_html_path,
        batches=batches,
        title=title or "Multi-batch Scatter",
        xlabel=xlabel or resolved_x_col,
        ylabel=ylabel or resolved_y_col,
        connect_points=connect_points,
    )
    resolved_summary_path.parent.mkdir(parents=True, exist_ok=True)
    resolved_summary_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    return PlotResult(task_name="plot_multi_batch_scatter", image_path=export_result.primary_path, metadata=metadata)


def _find_input_files(base_dir: Path, file_glob: str, recursive: bool) -> list[Path]:
    iterator = base_dir.rglob(file_glob) if recursive else base_dir.glob(file_glob)
    return sorted((path.resolve() for path in iterator if path.is_file()), key=_natural_path_sort_key)


def _natural_path_sort_key(path: Path) -> tuple[object, ...]:
    text = path.stem
    flight_match = re.search(r"第\s*(\d+)\s*架次", text)
    if flight_match:
        prefix = text[: flight_match.start()].lower()
        suffix = text[flight_match.end() :].lower()
        return (prefix, int(flight_match.group(1)), *_split_numeric_text(suffix))
    return tuple(_split_numeric_text(text.lower()))


def _split_numeric_text(text: str) -> list[object]:
    parts = re.split(r"(\d+)", text)
    return [int(part) if part.isdigit() else part for part in parts if part]


def _resolve_coordinate_columns(
    coordinate_mode: str,
    x_col: str | None,
    y_col: str | None,
) -> tuple[str, str, str]:
    mode = str(coordinate_mode or "projected").strip().lower()
    if x_col and y_col:
        return str(x_col).strip(), str(y_col).strip(), mode
    if mode in {"geographic", "geo", "latlon", "lonlat"}:
        return "Longitude", "Latitude", "geographic"
    return "X", "Y", "projected"


def _make_batch_label(path: Path, base_dir: Path, label_from: str) -> str:
    mode = str(label_from or "stem").strip().lower()
    if mode == "parent":
        return path.parent.name
    if mode == "relative":
        return str(path.relative_to(base_dir).with_suffix(""))
    return path.stem


def _load_batch_points(
    path: Path,
    *,
    label: str,
    color: str,
    x_col: str,
    y_col: str,
    max_points: int | None,
) -> BatchPoints:
    frame = _read_table(path)
    resolved_x = _resolve_column(frame.columns, x_col)
    resolved_y = _resolve_column(frame.columns, y_col)
    points = pd.DataFrame(
        {
            "x": pd.to_numeric(frame[resolved_x], errors="coerce"),
            "y": pd.to_numeric(frame[resolved_y], errors="coerce"),
        }
    )
    points["row_number"] = frame.index.astype(int) + 2
    points = points.dropna(subset=["x", "y"]).reset_index(drop=True)
    if max_points is not None and max_points > 0 and len(points) > int(max_points):
        points = points.iloc[_sample_indices(len(points), int(max_points))].reset_index(drop=True)
    return BatchPoints(label=label, source_path=path, color=color, frame=points)


def _read_table(path: Path) -> pd.DataFrame:
    errors: list[str] = []
    for encoding in _ENCODINGS:
        try:
            return pd.read_csv(path, encoding=encoding, sep=None, engine="python", skipinitialspace=True)
        except Exception as exc:
            errors.append(f"{encoding}: {exc}")
    raise ValueError(f"Could not read table {path}. Tried encodings: {'; '.join(errors)}")


def _resolve_column(columns: Iterable[str], requested: str) -> str:
    cleaned = {str(column).strip().lstrip("/"): column for column in columns}
    requested_clean = str(requested).strip().lstrip("/")
    if requested_clean in cleaned:
        return str(cleaned[requested_clean])
    lower_map = {name.lower(): column for name, column in cleaned.items()}
    if requested_clean.lower() in lower_map:
        return str(lower_map[requested_clean.lower()])
    for x_candidate, y_candidate in (*_PROJECTED_PAIRS, *_GEOGRAPHIC_PAIRS):
        if requested_clean.lower() in {x_candidate.lower(), y_candidate.lower()}:
            for candidate in (x_candidate, y_candidate):
                if candidate.lower() == requested_clean.lower() and candidate.lower() in lower_map:
                    return str(lower_map[candidate.lower()])
    raise ValueError(f"Missing required column '{requested}'. Available columns: {list(columns)}")


def _sample_indices(length: int, limit: int) -> list[int]:
    if limit >= length:
        return list(range(length))
    if limit == 1:
        return [0]
    step = (length - 1) / float(limit - 1)
    return sorted({round(index * step) for index in range(limit)})


def _build_metadata(
    *,
    base_dir: Path,
    batches: Sequence[BatchPoints],
    coordinate_mode: str,
    x_col: str,
    y_col: str,
    image_paths: dict[str, Path],
    html_path: Path,
    summary_json_path: Path,
) -> dict[str, object]:
    batch_meta = [
        {
            "label": batch.label,
            "source_path": str(batch.source_path),
            "color": batch.color,
            "rows": batch.row_count,
            "x_min": float(batch.frame["x"].min()),
            "x_max": float(batch.frame["x"].max()),
            "y_min": float(batch.frame["y"].min()),
            "y_max": float(batch.frame["y"].max()),
        }
        for batch in batches
    ]
    return {
        "input_dir": str(base_dir),
        "coordinate_mode": coordinate_mode,
        "x_col": x_col,
        "y_col": y_col,
        "batch_count": len(batches),
        "total_rows": sum(batch.row_count for batch in batches),
        "batches": batch_meta,
        "image_paths": {image_format: str(path) for image_format, path in image_paths.items()},
        "html_path": str(html_path),
        "summary_json_path": str(summary_json_path),
    }


def _write_interactive_html(
    path: Path,
    *,
    batches: Sequence[BatchPoints],
    title: str,
    xlabel: str,
    ylabel: str,
    connect_points: bool,
) -> None:
    traces = []
    for batch in batches:
        customdata = [
            [batch.label, str(batch.source_path.name), int(row_number)]
            for row_number in batch.frame["row_number"].tolist()
        ]
        traces.append(
            {
                "type": "scattergl",
                "mode": "lines+markers" if connect_points else "markers",
                "name": batch.label,
                "x": batch.frame["x"].round(6).tolist(),
                "y": batch.frame["y"].round(6).tolist(),
                "customdata": customdata,
                "line": {"color": batch.color, "width": 1.2},
                "marker": {"color": batch.color, "size": 5},
                "hovertemplate": (
                    "批次: %{customdata[0]}<br>"
                    "文件: %{customdata[1]}<br>"
                    f"{html.escape(xlabel)}: %{{x}}<br>"
                    f"{html.escape(ylabel)}: %{{y}}<br>"
                    "源行: %{customdata[2]}<extra></extra>"
                ),
            }
        )
    layout = {
        "title": title,
        "xaxis": {"title": xlabel, "scaleanchor": "y", "scaleratio": 1},
        "yaxis": {"title": ylabel},
        "legend": {"title": {"text": "Batch"}},
        "hovermode": "closest",
        "template": "plotly_white",
        "margin": {"l": 70, "r": 30, "t": 70, "b": 60},
    }
    document = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)}</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    html, body, #plot {{ width: 100%; height: 100%; margin: 0; }}
    body {{ font-family: "Microsoft YaHei", Arial, sans-serif; }}
  </style>
</head>
<body>
  <div id="plot"></div>
  <script>
    const traces = {json.dumps(traces, ensure_ascii=False)};
    const layout = {json.dumps(layout, ensure_ascii=False)};
    Plotly.newPlot("plot", traces, layout, {{responsive: true, displaylogo: false}});
  </script>
</body>
</html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")
