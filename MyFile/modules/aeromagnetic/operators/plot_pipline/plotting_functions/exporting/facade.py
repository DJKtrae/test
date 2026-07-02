from __future__ import annotations

from pathlib import Path
from typing import Iterable

from matplotlib.figure import Figure

from plotting_functions.exporting.figure_export import FigureExportResult, export_figure


def export_image_files_from_matplotlib_figure(
    fig: Figure,
    output_path: str | Path,
    *,
    formats: Iterable[str] | None = None,
    dpi: int = 300,
    bbox_inches: str | None = "tight",
) -> FigureExportResult:
    return export_figure(fig, output_path, formats=formats, dpi=dpi, bbox_inches=bbox_inches)


def export_multi_format_outputs_from_plot_figure(
    fig: Figure,
    output_path: str | Path,
    *,
    formats: Iterable[str],
    dpi: int = 300,
    bbox_inches: str | None = "tight",
) -> FigureExportResult:
    return export_figure(fig, output_path, formats=formats, dpi=dpi, bbox_inches=bbox_inches)
