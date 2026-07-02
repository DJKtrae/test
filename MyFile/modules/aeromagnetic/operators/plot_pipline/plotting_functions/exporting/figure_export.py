from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from matplotlib.figure import Figure

SUPPORTED_IMAGE_FORMATS = ("png", "jpg", "jpeg", "svg", "pdf")


@dataclass(frozen=True)
class FigureExportResult:
    primary_path: Path
    paths: dict[str, Path]


def normalize_image_format(value: str) -> str:
    image_format = str(value).strip().lower().lstrip(".")
    if image_format == "jpeg":
        return "jpg"
    if image_format not in SUPPORTED_IMAGE_FORMATS:
        raise ValueError(f"Unsupported image format '{value}'. Supported formats: {', '.join(SUPPORTED_IMAGE_FORMATS)}")
    return image_format


def normalize_image_formats(values: Iterable[str] | None) -> tuple[str, ...]:
    if values is None:
        return ("png",)
    formats = tuple(dict.fromkeys(normalize_image_format(value) for value in values))
    if not formats:
        raise ValueError("At least one image format is required.")
    return formats


def export_figure(
    fig: Figure,
    output_path: str | Path,
    *,
    formats: Iterable[str] | None = None,
    dpi: int = 300,
    bbox_inches: str | None = "tight",
) -> FigureExportResult:
    output_path = Path(output_path).resolve()
    image_formats = normalize_image_formats(formats)
    primary_format = image_formats[0]
    output_path = output_path.with_suffix(f".{primary_format}") if output_path.suffix else output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)

    paths: dict[str, Path] = {}
    for image_format in image_formats:
        path = output_path if image_format == primary_format else output_path.with_suffix(f".{image_format}")
        fig.savefig(path, format=image_format, dpi=int(dpi), bbox_inches=bbox_inches)
        paths[image_format] = path

    return FigureExportResult(primary_path=output_path, paths=paths)
