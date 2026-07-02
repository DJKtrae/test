from __future__ import annotations

import re
from typing import Any, Sequence

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, Colormap, ListedColormap, to_rgba

from plotting_functions.common.models import GridResult, LevelResult
from plotting_functions.levels import run_levels

DEFAULT_FILL_LEVEL_METHOD = "cumulative_freq"
DEFAULT_FILL_LEVEL_COUNT = 15
DEFAULT_FILL_COLORMAP = "viridis"

COLOR_ALIASES = {
    "black": "#000000",
    "gray": "#808080",
    "grey": "#808080",
    "light_gray": "#d9d9d9",
    "light_grey": "#d9d9d9",
    "dark_gray": "#404040",
    "dark_grey": "#404040",
    "white": "#ffffff",
    "red": "#d7191c",
    "blue": "#2b83ba",
}

COLOR_PALETTES = {
    "geophysical_rainbow": ["#151A84", "#4575b4", "#74add1", "#abd9e9", "#ffffbf", "#fdae61", "#f46d43", "#d73027", "#a50026"],
    "geophysical rainbow": ["#313695", "#4575b4", "#74add1", "#abd9e9", "#ffffbf", "#fdae61", "#d73027", "#a50026"],
    "terrain_standard": ["#00441b", "#238b45", "#74c476", "#c7e9b4", "#fee391", "#fec44f", "#d95f0e", "#8c510a", "#f7f7f7"],
    "diverging_standard": ["#2166ac", "#4393c3", "#92c5de", "#d1e5f0", "#f7f7f7", "#fddbc7", "#f4a582", "#d6604d", "#b2182b"],
    "colorblind_safe": ["#0072B2", "#56B4E9", "#009E73", "#F0E442", "#E69F00", "#D55E00", "#CC79A7", "#000000"],
    "colorblind-safe": ["#0072B2", "#56B4E9", "#009E73", "#F0E442", "#E69F00", "#D55E00", "#CC79A7", "#000000"],
    "geologic_time": ["#67a9cf", "#1c9099", "#016c59", "#addd8e", "#ffffb2", "#fecc5c", "#fd8d3c", "#f03b20", "#bd0026", "#54278f"],
    "geologic time": ["#67a9cf", "#1c9099", "#016c59", "#addd8e", "#ffffb2", "#fecc5c", "#fd8d3c", "#f03b20", "#bd0026", "#54278f"],
    "geochem_anomaly": ["#d7eff3", "#9bd7c4", "#5aae61", "#fee08b", "#fdae61", "#f46d43", "#d73027", "#7f0000"],
    "magnetic_diverging": ["#313695", "#4575b4", "#74add1", "#e0f3f8", "#f7f7f7", "#fee090", "#f46d43", "#d73027", "#a50026"],
    "print_gray": ["#f7f7f7", "#d9d9d9", "#bdbdbd", "#969696", "#737373", "#525252", "#252525"],
}

SUPPORTED_FILL_COLORMAPS = ("viridis", "plasma", "turbo", "jet", "terrain", *tuple(COLOR_PALETTES))


def _split_tokens(values: Any, *, field_name: str, allow_string: bool) -> list[Any]:
    if values is None:
        return []
    if allow_string and isinstance(values, str):
        return [item.strip() for item in re.split(r"[\s,;\n\r]+", values) if item.strip()]
    if isinstance(values, (list, tuple)):
        return [item for item in values if str(item).strip()]
    raise ValueError(f"'{field_name}' must be a string or array.")


def parse_number_sequence(values: Any, *, field_name: str, allow_string: bool = True) -> list[float] | None:
    tokens = _split_tokens(values, field_name=field_name, allow_string=allow_string)
    if not tokens:
        return None

    numbers: list[float] = []
    for item in tokens:
        try:
            numbers.append(float(item))
        except Exception as exc:
            raise ValueError(f"'{field_name}' contains a non-numeric value: {item}") from exc
    return numbers


def resolve_color_name(color: Any) -> str:
    raw_color = str(color).strip()
    return COLOR_ALIASES.get(raw_color.lower().replace("-", "_"), raw_color)


def parse_color_sequence(values: Any, *, field_name: str, allow_string: bool = True) -> list[str] | None:
    tokens = _split_tokens(values, field_name=field_name, allow_string=allow_string)
    if not tokens:
        return None

    colors: list[str] = []
    for item in tokens:
        color = resolve_color_name(item)
        try:
            to_rgba(color)
        except Exception as exc:
            raise ValueError(f"'{field_name}' contains an invalid matplotlib color: {color}") from exc
        colors.append(color)
    return colors


def resolve_fill_level_count(
    raw_count: Any,
    fill_level_values: Sequence[float] | None,
    *,
    default: int = DEFAULT_FILL_LEVEL_COUNT,
) -> int:
    inferred_count = raw_count
    if inferred_count in (None, "") and fill_level_values is not None:
        inferred_count = len(fill_level_values) - 1
    if inferred_count in (None, ""):
        inferred_count = default

    try:
        level_count = int(inferred_count)
    except Exception as exc:
        raise ValueError("fill level count must be an integer.") from exc
    if level_count <= 0:
        raise ValueError("fill level count must be greater than 0.")
    return level_count


def resolve_level_result(
    grid_result: GridResult,
    *,
    fill_level_method: str = DEFAULT_FILL_LEVEL_METHOD,
    fill_level_count: int = DEFAULT_FILL_LEVEL_COUNT,
    fill_level_values: Sequence[float] | None = None,
) -> LevelResult:
    return run_levels(
        fill_level_method,
        grid_result,
        level_count=int(fill_level_count),
        level_values=fill_level_values,
    )


def extract_level_boundaries(level_result: LevelResult) -> np.ndarray | None:
    if level_result.levels_frame.empty or "level" not in level_result.levels_frame.columns:
        return None

    boundaries = np.unique(level_result.levels_frame["level"].to_numpy(dtype=float))
    return boundaries if boundaries.size >= 2 else None


def resolve_colormap_name(cmap_name: str | None = None) -> str:
    raw_name = str(cmap_name or DEFAULT_FILL_COLORMAP).strip() or DEFAULT_FILL_COLORMAP
    return raw_name.lower().replace("-", "_")


def build_fill_style(
    *,
    boundaries: np.ndarray | None,
    cmap_name: str = DEFAULT_FILL_COLORMAP,
    fill_colors: Sequence[str] | None = None,
) -> tuple[Colormap, BoundaryNorm | None]:
    if fill_colors is not None:
        expected_count = len(boundaries) - 1 if boundaries is not None else None
        if expected_count is not None and len(fill_colors) != expected_count:
            raise ValueError(
                f"fill_colors must contain {expected_count} colors for the current fill levels; got {len(fill_colors)}."
            )
        cmap: Colormap = ListedColormap([str(color).strip() for color in fill_colors], name="custom_fill_colors")
        norm = BoundaryNorm(boundaries, cmap.N, clip=True) if boundaries is not None else None
        return cmap, norm

    palette_key = resolve_colormap_name(cmap_name)
    palette = COLOR_PALETTES.get(palette_key) or COLOR_PALETTES.get(str(cmap_name).strip().lower())
    if palette is not None:
        cmap = ListedColormap(palette, name=palette_key)
        if boundaries is not None:
            cmap = ListedColormap(plt.get_cmap(cmap)(np.linspace(0, 1, len(boundaries) - 1)), name=palette_key)
            return cmap, BoundaryNorm(boundaries, cmap.N, clip=True)
        return cmap, None

    if boundaries is not None:
        cmap = plt.get_cmap(str(cmap_name).strip() or DEFAULT_FILL_COLORMAP, len(boundaries) - 1)
        return cmap, BoundaryNorm(boundaries, cmap.N, clip=True)

    return plt.get_cmap(str(cmap_name).strip() or DEFAULT_FILL_COLORMAP), None
