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
    "geophysical rainbow": ["#313695", "#4575b4", "#74add1", "#abd9e9", "#ffffbf", "#fdae61", "#f46d43", "#d73027", "#a50026"],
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


def _merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_dicts(merged[key], value)
        else:
            merged[key] = value
    return merged


CONTOUR_MAP_TEMPLATES: dict[str, dict[str, Any]] = {
    "geochem_exploration": {
        "colorbar_label": "Value",
        "layout": {"figsize": [12, 9], "dpi": 300},
        "text": {
            "title": {"fontsize": 16},
            "axis_label": {"fontsize": 12},
            "tick": {"fontsize": 10},
            "contour_label": {"fontsize": 8},
            "colorbar_label": {"fontsize": 11},
            "colorbar_tick": {"fontsize": 9},
            "legend": {"fontsize": 9},
            "scale_bar": {"fontsize": 9},
            "north_arrow": {"fontsize": 12},
        },
        "fill_colormap": "geochem_anomaly",
        "fill_levels": {"method": "cumulative_freq", "level_count": 15},
        "contour_lines": {"color": "black", "width": 0.7, "highlight_width": 1.6, "label_fmt": "%.2f"},
        "map_elements": {
            "frame": {"enabled": True, "linewidth": 1.5, "color": "black"},
            "coordinate_grid": {"enabled": True, "major_interval": 5000, "minor_interval": 2500, "color": "0.45", "linestyle": "--", "linewidth": 0.6, "alpha": 0.55, "show_top": True, "show_right": True, "top_labels": True, "right_labels": True},
            "scale_bar": {"enabled": True, "ratio": "1:50000", "length": 5000, "unit": "km", "label": "5 km", "numeric_label": "1:50,000", "x_fraction": 0.08, "y_fraction": 0.08},
            "north_arrow": {"enabled": True, "style": "triangle", "x": 0.92, "y": 0.83, "size": 0.08},
        },
        "legend": {"enabled": True, "title": "解释要素", "loc": "upper left", "major_label": "主等值线", "highlight_label": "异常阈值线"},
        "colorbar": {"enabled": True, "unit": "ppm", "orientation": "vertical", "shrink": 0.9, "pad": 0.03},
        "image_formats": ["png", "svg"],
    },
    "aeromagnetic_contour": {
        "colorbar_label": "ΔT",
        "layout": {"figsize": [12, 9], "dpi": 300},
        "text": {
            "title": {"fontsize": 16},
            "axis_label": {"fontsize": 12},
            "tick": {"fontsize": 10},
            "contour_label": {"fontsize": 8},
            "colorbar_label": {"fontsize": 11},
            "colorbar_tick": {"fontsize": 9},
            "legend": {"fontsize": 9},
            "scale_bar": {"fontsize": 9},
            "north_arrow": {"fontsize": 12},
        },
        "fill_colormap": "magnetic_diverging",
        "fill_levels": {"method": "cumulative_freq", "level_count": 18},
        "contour_lines": {"color": "dark_gray", "width": 0.65, "highlight_width": 1.4, "label_fmt": "%.0f"},
        "map_elements": {
            "frame": {"enabled": True, "linewidth": 1.5, "color": "black"},
            "coordinate_grid": {"enabled": True, "x_major_interval": 500, "y_major_interval": 1000, "x_minor_interval": 250, "y_minor_interval": 500, "color": "0.45", "linestyle": "--", "linewidth": 0.55, "alpha": 0.5, "show_top": True, "show_right": True, "top_labels": True, "right_labels": True},
            "scale_bar": {"enabled": False, "ratio": "1:50000", "length": 5000, "unit": "km", "label": "5 km", "numeric_label": "1:50,000", "x_fraction": 0.08, "y_fraction": 0.08},
            "north_arrow": {"enabled": True, "style": "triangle", "x": 0.92, "y": 0.83, "size": 0.08},
        },
        "legend": {"enabled": True, "title": "解释要素", "loc": "upper left", "major_label": "主等值线", "highlight_label": "零值/重点线"},
        "colorbar": {"enabled": True, "label": "ΔT", "unit": "nT", "orientation": "vertical", "shrink": 0.9, "pad": 0.03},
        "image_formats": ["png", "svg"],
    },
}


def apply_contour_template_options(options: dict[str, Any]) -> dict[str, Any]:
    template_name = str(options.get("map_template") or "").strip()
    if not template_name:
        return options
    template = CONTOUR_MAP_TEMPLATES.get(template_name)
    if template is None:
        raise ValueError(f"Unknown contour map_template: {template_name}")
    return _merge_dicts(template, options)


def build_contour_kwargs_from_job_options(
    options: dict[str, Any],
    *,
    default_fill_level_method: str = DEFAULT_FILL_LEVEL_METHOD,
    default_fill_level_count: int = DEFAULT_FILL_LEVEL_COUNT,
    default_line_width: float = 0.6,
) -> dict[str, Any]:
    options = apply_contour_template_options(options)
    kwargs = _build_common_kwargs(options)

    fill_levels = options.get("fill_levels") or {}
    contour_lines = options.get("contour_lines") or {}
    if not isinstance(fill_levels, dict):
        raise ValueError("job.options.fill_levels must be an object")
    if not isinstance(contour_lines, dict):
        raise ValueError("job.options.contour_lines must be an object")

    unsupported_option_keys = sorted(set(options) & {"frame", "coordinate_grid", "scale_bar", "north_arrow", "notes"})
    unsupported_layout_text_keys = sorted(set(options.get("layout") or {}) & {"title_fontsize", "axis_label_fontsize", "tick_fontsize"})
    unsupported_colorbar_text_keys = sorted(set(options.get("colorbar") or {}) & {"tick_fontsize", "label_fontsize"})
    unsupported_legend_text_keys = sorted(set(options.get("legend") or {}) & {"fontsize", "title_fontsize"})
    unsupported_map_text_keys: list[str] = []
    map_elements = options.get("map_elements") or {}
    if isinstance(map_elements, dict):
        for element_name, text_keys in {
            "coordinate_grid": {"tick_fontsize", "fontsize"},
            "scale_bar": {"fontsize", "numeric_fontsize"},
            "north_arrow": {"fontsize"},
            "notes": {"fontsize"},
        }.items():
            element_options = map_elements.get(element_name) or {}
            if isinstance(element_options, dict):
                unsupported_map_text_keys.extend(
                    f"map_elements.{element_name}.{key}" for key in sorted(set(element_options) & text_keys)
                )
    scale_bar = map_elements.get("scale_bar") if isinstance(map_elements, dict) else {}
    unsupported_scale_bar_keys = (
        ["map_elements.scale_bar.height_fraction"]
        if isinstance(scale_bar, dict) and "height_fraction" in scale_bar
        else []
    )
    unsupported_fill_keys = sorted(set(fill_levels) & {"values", "levels", "preset", "cmap", "colormap", "fill_colors"})
    unsupported_contour_keys = sorted(set(contour_lines) & {"minor_values", "show_minor", "minor_width"})
    unsupported_contour_text_keys = sorted(set(contour_lines) & {"label_fontsize"})
    if unsupported_option_keys:
        raise ValueError(
            "plot_contour_map map adornments must be nested under job.options.map_elements; "
            f"unsupported option keys: {unsupported_option_keys}"
        )
    unsupported_text_keys = unsupported_layout_text_keys + unsupported_colorbar_text_keys + unsupported_legend_text_keys + unsupported_map_text_keys + unsupported_contour_text_keys
    if unsupported_text_keys:
        raise ValueError(
            "Use job.options.text for all title, axis, tick, legend, colorbar, contour label, and map element font settings; "
            f"unsupported text option keys: {unsupported_text_keys}"
        )
    if unsupported_fill_keys:
        raise ValueError(
            "plot_contour_map fill levels use only job.options.fill_colormap, "
            "job.options.fill_levels.level_values, and job.options.fill_levels.colors; "
            f"unsupported fill_levels keys: {unsupported_fill_keys}"
        )
    if unsupported_contour_keys:
        raise ValueError(
            "plot_contour_map supports only main and highlight contour lines; "
            f"unsupported contour_lines keys: {unsupported_contour_keys}"
        )
    if unsupported_scale_bar_keys:
        raise ValueError(
            "Use job.options.map_elements.scale_bar.tick_height_fraction; "
            f"unsupported scale_bar keys: {unsupported_scale_bar_keys}"
        )

    raw_fill_level_values = fill_levels.get("level_values")
    fill_level_values = parse_number_sequence(raw_fill_level_values, field_name="job.options.fill_levels.level_values")
    fill_level_count = resolve_fill_level_count(
        fill_levels.get("level_count"),
        fill_level_values,
        default=default_fill_level_count,
    )

    requested_fill_colormap = options.get("fill_colormap") or DEFAULT_FILL_COLORMAP

    kwargs.update({
        "fill_level_method": str(fill_levels.get("method", default_fill_level_method)),
        "fill_level_count": fill_level_count,
        "fill_level_values": fill_level_values,
        "fill_colormap": str(requested_fill_colormap),
        "fill_colors": parse_color_sequence(fill_levels.get("colors"), field_name="job.options.fill_levels.colors"),
        "contour_line_values": parse_number_sequence(contour_lines.get("values"), field_name="job.options.contour_lines.values"),
        "contour_highlight_values": parse_number_sequence(contour_lines.get("highlight_values"), field_name="job.options.contour_lines.highlight_values"),
        "contour_line_color": resolve_color_name(contour_lines.get("color", "black")),
        "contour_line_width": float(contour_lines.get("width", default_line_width)),
        "contour_highlight_width": float(contour_lines["highlight_width"]) if contour_lines.get("highlight_width") is not None else None,
        "contour_label_fmt": contour_lines.get("label_fmt"),
        "contour_label_fontsize": None,
    })
    return kwargs


def build_contour_kwargs_from_web_payload(
    payload: dict[str, Any],
    *,
    default_fill_level_method: str = DEFAULT_FILL_LEVEL_METHOD,
    default_fill_level_count: int = DEFAULT_FILL_LEVEL_COUNT,
    default_line_width: float = 0.8,
) -> dict[str, Any]:
    contour_lines = payload.get("contourLines") or {}
    if not isinstance(contour_lines, dict):
        raise ValueError("'contourLines' must be an object.")

    fill_level_values = parse_number_sequence(payload.get("fillLevelValues"), field_name="fillLevelValues")
    fill_level_count = resolve_fill_level_count(
        payload.get("fillLevelCount"),
        fill_level_values,
        default=default_fill_level_count,
    )

    return {
        "x_col": str(payload.get("xCol") or "x").strip() or "x",
        "y_col": str(payload.get("yCol") or "y").strip() or "y",
        "value_col": str(payload.get("valueCol") or "value").strip() or "value",
        "title": str(payload.get("title") or "").strip() or None,
        "xlabel": str(payload.get("xlabel") or "").strip() or None,
        "ylabel": str(payload.get("ylabel") or "").strip() or None,
        "colorbar_label": str(payload.get("colorbarLabel") or "").strip() or None,
        "fill_level_method": str(payload.get("fillLevelMethod") or default_fill_level_method).strip() or default_fill_level_method,
        "fill_level_count": fill_level_count,
        "fill_level_values": fill_level_values,
        "fill_colormap": str(payload.get("fillColormap") or DEFAULT_FILL_COLORMAP).strip() or DEFAULT_FILL_COLORMAP,
        "fill_colors": parse_color_sequence(payload.get("fillColors"), field_name="fillColors"),
        "contour_line_values": parse_number_sequence(contour_lines.get("values"), field_name="contourLines.values"),
        "contour_highlight_values": parse_number_sequence(contour_lines.get("highlightValues"), field_name="contourLines.highlightValues"),
        "contour_line_color": str(contour_lines.get("color") or "black").strip() or "black",
        "contour_line_width": float(contour_lines.get("width") or default_line_width),
        "contour_highlight_width": float(contour_lines["highlightWidth"]) if contour_lines.get("highlightWidth") not in (None, "") else None,
        "contour_label_fmt": str(contour_lines.get("labelFmt") or "").strip() or None,
        "contour_label_fontsize": float(contour_lines["labelFontsize"]) if contour_lines.get("labelFontsize") not in (None, "") else None,
    }


def _build_common_kwargs(options: dict[str, Any]) -> dict[str, Any]:
    layout = options.get("layout") or {}
    map_elements = options.get("map_elements") or {}
    colorbar = options.get("colorbar") or {}
    legend = options.get("legend") or {}
    text = options.get("text") or {}
    for name, value in (("layout", layout), ("map_elements", map_elements), ("colorbar", colorbar), ("legend", legend), ("text", text)):
        if not isinstance(value, dict):
            raise ValueError(f"job.options.{name} must be an object")
    return {
        "x_col": str(options.get("x_col", "x")),
        "y_col": str(options.get("y_col", "y")),
        "value_col": str(options.get("value_col", "value")),
        "title": options.get("title"),
        "xlabel": options.get("xlabel"),
        "ylabel": options.get("ylabel"),
        "colorbar_label": options.get("colorbar_label"),
        "figsize": layout.get("figsize") or options.get("figsize"),
        "dpi": layout.get("dpi", options.get("dpi", 300)),
        "map_frame": map_elements.get("frame"),
        "coordinate_grid": map_elements.get("coordinate_grid"),
        "scale_bar": map_elements.get("scale_bar"),
        "north_arrow": map_elements.get("north_arrow"),
        "map_notes": map_elements.get("notes"),
        "legend_options": legend,
        "colorbar_options": colorbar,
        "text_options": text,
    }
