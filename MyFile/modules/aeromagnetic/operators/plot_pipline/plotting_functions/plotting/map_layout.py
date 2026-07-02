from __future__ import annotations

from typing import Any, Sequence

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon
from matplotlib.ticker import FuncFormatter, MaxNLocator, MultipleLocator, ScalarFormatter
from mpl_toolkits.axes_grid1 import make_axes_locatable

from plotting_functions.plotting.level_style import resolve_color_name


def ensure_chinese_font() -> None:
    preferred = (
        "Microsoft YaHei",
        "SimHei",
        "SimSun",
        "Noto Sans CJK SC",
        "Noto Sans CJK TC",
        "WenQuanYi Micro Hei",
        "Arial Unicode MS",
    )
    for name in preferred:
        try:
            font_manager.findfont(name, fallback_to_default=False)
            plt.rcParams["font.sans-serif"] = [name, *plt.rcParams.get("font.sans-serif", [])]
            plt.rcParams["axes.unicode_minus"] = False
            return
        except Exception:
            continue


def apply_text_font_defaults(text_options: dict[str, Any] | None = None) -> None:
    ensure_chinese_font()
    family = get_text_font_family(text_options)
    if family:
        plt.rcParams["font.sans-serif"] = [family, *plt.rcParams.get("font.sans-serif", [])]
    plt.rcParams["axes.unicode_minus"] = False


def get_text_role_options(text_options: dict[str, Any] | None, role: str) -> dict[str, Any]:
    opts = as_options(text_options)
    role_options = opts.get(role)
    return role_options if isinstance(role_options, dict) else {}


def get_text_font_family(text_options: dict[str, Any] | None, role: str | None = None) -> str | None:
    opts = as_options(text_options)
    if role:
        role_family = get_text_role_options(opts, role).get("font_family")
        if role_family not in (None, ""):
            return str(role_family)
    family = opts.get("font_family")
    return str(family) if family not in (None, "") else None


def get_text_fontsize(
    text_options: dict[str, Any] | None,
    role: str,
    default: float | int | None = None,
    *keys: str,
) -> float | None:
    role_options = get_text_role_options(text_options, role)
    for key in (*keys, "fontsize"):
        value = role_options.get(key)
        if value not in (None, ""):
            return float(value)
    opts = as_options(text_options)
    for key in (f"{role}_fontsize", *keys):
        value = opts.get(key)
        if value not in (None, ""):
            return float(value)
    return float(default) if default not in (None, "") else None


def text_kwargs(
    text_options: dict[str, Any] | None,
    role: str,
    *,
    fontsize: float | int | None = None,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {}
    if fontsize in (None, ""):
        fontsize = get_text_fontsize(text_options, role)
    if fontsize not in (None, ""):
        kwargs["fontsize"] = float(fontsize)
    family = get_text_font_family(text_options, role)
    if family:
        kwargs["fontfamily"] = family
    return kwargs


def apply_axis_tick_text_style(
    ax,
    text_options: dict[str, Any] | None = None,
    *,
    fontsize: float | int | None = None,
) -> None:
    tick_fontsize = get_text_fontsize(text_options, "tick", fontsize)
    if tick_fontsize is not None:
        ax.tick_params(axis="both", labelsize=tick_fontsize)
    family = get_text_font_family(text_options, "tick")
    if family:
        for label in [*ax.get_xticklabels(), *ax.get_yticklabels()]:
            label.set_fontfamily(family)


def apply_colorbar_text_style(
    colorbar,
    text_options: dict[str, Any] | None = None,
    *,
    label_fontsize: float | int | None = None,
    tick_fontsize: float | int | None = None,
) -> None:
    label_size = get_text_fontsize(text_options, "colorbar_label", label_fontsize, "label_fontsize")
    tick_size = get_text_fontsize(text_options, "colorbar_tick", tick_fontsize, "tick_fontsize")
    if label_size is not None:
        colorbar.ax.yaxis.label.set_size(label_size)
        colorbar.ax.xaxis.label.set_size(label_size)
    if tick_size is not None:
        colorbar.ax.tick_params(labelsize=tick_size)
    label_family = get_text_font_family(text_options, "colorbar_label")
    tick_family = get_text_font_family(text_options, "colorbar_tick")
    if label_family:
        colorbar.ax.yaxis.label.set_fontfamily(label_family)
        colorbar.ax.xaxis.label.set_fontfamily(label_family)
    if tick_family:
        for label in colorbar.ax.get_yticklabels() + colorbar.ax.get_xticklabels():
            label.set_fontfamily(tick_family)


def as_options(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def is_enabled(options: dict[str, Any] | None, *, default: bool = False) -> bool:
    opts = as_options(options)
    return bool(opts.get("enabled", default))


def pair_option(value: Any, default: tuple[float, float]) -> tuple[float, float]:
    if value is None:
        return default
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (float(value[0]), float(value[1]))
    raise ValueError("Expected a 2-item list/tuple")


def apply_plain_axis_numbers(ax) -> None:
    for axis in (ax.xaxis, ax.yaxis):
        formatter = ScalarFormatter(useOffset=False)
        formatter.set_scientific(False)
        axis.set_major_formatter(formatter)
    ax.ticklabel_format(axis="both", style="plain", useOffset=False)


def apply_map_frame(ax, options: dict[str, Any] | None) -> None:
    opts = as_options(options)
    if not is_enabled(opts, default=True):
        return
    color = resolve_color_name(opts.get("color", "black"))
    linewidth = float(opts.get("linewidth", opts.get("width", 1.2)))
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color(color)
        spine.set_linewidth(linewidth)


def apply_coordinate_grid(ax, options: dict[str, Any] | None, *, text_options: dict[str, Any] | None = None) -> None:
    opts = as_options(options)
    if not is_enabled(opts, default=False):
        return
    color = resolve_color_name(opts.get("color", "0.45"))
    linestyle = str(opts.get("linestyle", "--"))
    linewidth = float(opts.get("linewidth", 0.6))
    alpha = float(opts.get("alpha", 0.65))
    major_interval = opts.get("major_interval")
    minor_interval = opts.get("minor_interval")
    x_major_interval = opts.get("x_major_interval", major_interval)
    y_major_interval = opts.get("y_major_interval", major_interval)
    x_minor_interval = opts.get("x_minor_interval", minor_interval)
    y_minor_interval = opts.get("y_minor_interval", minor_interval)
    x_tick_count = opts.get("x_tick_count", opts.get("tick_count"))
    y_tick_count = opts.get("y_tick_count", opts.get("tick_count"))
    if x_major_interval not in (None, ""):
        ax.xaxis.set_major_locator(MultipleLocator(float(x_major_interval)))
    elif x_tick_count not in (None, ""):
        ax.xaxis.set_major_locator(MaxNLocator(nbins=int(x_tick_count)))
    if y_major_interval not in (None, ""):
        ax.yaxis.set_major_locator(MultipleLocator(float(y_major_interval)))
    elif y_tick_count not in (None, ""):
        ax.yaxis.set_major_locator(MaxNLocator(nbins=int(y_tick_count)))
    if x_minor_interval not in (None, ""):
        ax.xaxis.set_minor_locator(MultipleLocator(float(x_minor_interval)))
    if y_minor_interval not in (None, ""):
        ax.yaxis.set_minor_locator(MultipleLocator(float(y_minor_interval)))
    if x_minor_interval not in (None, "") or y_minor_interval not in (None, ""):
        ax.grid(True, which="minor", linestyle=":", linewidth=max(linewidth * 0.65, 0.1), color=color, alpha=alpha * 0.55)
    ax.grid(True, which="major", linestyle=linestyle, linewidth=linewidth, color=color, alpha=alpha)
    tick_fontsize = opts.get("tick_fontsize", opts.get("fontsize"))
    tick_params = {
        "top": bool(opts.get("show_top", opts.get("top_labels", True))),
        "right": bool(opts.get("show_right", opts.get("right_labels", True))),
        "labeltop": bool(opts.get("top_labels", True)),
        "labelright": bool(opts.get("right_labels", True)),
        "direction": "out",
    }
    if tick_fontsize not in (None, ""):
        tick_params["labelsize"] = float(tick_fontsize)
    ax.tick_params(**tick_params)
    apply_axis_tick_text_style(ax, text_options, fontsize=tick_fontsize)
    unit = str(opts.get("unit", "")).strip().lower()
    if unit == "km":
        formatter = FuncFormatter(lambda value, _pos: f"{value / 1000:g}")
        ax.xaxis.set_major_formatter(formatter)
        ax.yaxis.set_major_formatter(formatter)
        ax.set_xlabel(str(opts.get("xlabel", "X (km)")), **text_kwargs(text_options, "axis_label"))
        ax.set_ylabel(str(opts.get("ylabel", "Y (km)")), **text_kwargs(text_options, "axis_label"))


def add_scale_bar(ax, options: dict[str, Any] | None, *, text_options: dict[str, Any] | None = None) -> None:
    opts = as_options(options)
    if not is_enabled(opts, default=False):
        return
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()
    x_range = xmax - xmin
    y_range = ymax - ymin
    if x_range <= 0 or y_range <= 0:
        return
    length = opts.get("length")
    if length in (None, ""):
        raw = x_range / 5.0
        magnitude = 10 ** np.floor(np.log10(raw))
        length = round(raw / magnitude) * magnitude
    length = float(length)
    x0 = xmin + x_range * float(opts.get("x_fraction", 0.08))
    y0 = ymin + y_range * float(opts.get("y_fraction", 0.08))
    linewidth = float(opts.get("linewidth", 3.0))
    tick_linewidth = float(opts.get("tick_linewidth", linewidth * 0.7))
    tick_height_fraction = float(opts.get("tick_height_fraction", 0.01))
    label_offset_fraction = float(opts.get("label_offset_fraction", 0.025))
    numeric_label_offset_fraction = float(opts.get("numeric_label_offset_fraction", 0.035))
    color = resolve_color_name(opts.get("color", "black"))
    ax.plot([x0, x0 + length], [y0, y0], color=color, linewidth=linewidth, solid_capstyle="butt", zorder=10)
    ax.plot([x0, x0], [y0 - y_range * tick_height_fraction, y0 + y_range * tick_height_fraction], color=color, linewidth=tick_linewidth, zorder=10)
    ax.plot([x0 + length, x0 + length], [y0 - y_range * tick_height_fraction, y0 + y_range * tick_height_fraction], color=color, linewidth=tick_linewidth, zorder=10)
    unit = str(opts.get("unit", "m"))
    label_value = length / 1000 if unit.lower() == "km" else length
    label = str(opts.get("label") or f"{label_value:g} {unit}")
    ax.text(
        x0 + length / 2,
        y0 + y_range * label_offset_fraction,
        label,
        ha="center",
        va="bottom",
        color=color,
        **text_kwargs(text_options, "scale_bar", fontsize=float(opts.get("fontsize", 9))),
    )
    numeric_label = opts.get("numeric_label")
    if numeric_label in (None, ""):
        # Auto-calculate scale ratio from actual map dimensions
        fig = ax.figure
        pos = ax.get_position()
        axes_width_inches = pos.width * fig.get_figwidth()
        data_units_per_cm = x_range / (axes_width_inches * 2.54)
        scale_denom = data_units_per_cm * 100  # meters → cm
        if scale_denom > 0:
            magnitude = 10 ** np.floor(np.log10(scale_denom))
            scale_denom = round(scale_denom / magnitude) * magnitude
            numeric_label = f"1:{int(scale_denom):,}"
    if numeric_label:
        ax.text(
            x0 + length / 2,
            y0 - y_range * numeric_label_offset_fraction,
            str(numeric_label),
            ha="center",
            va="top",
            color=color,
            **text_kwargs(text_options, "scale_bar", fontsize=float(opts.get("numeric_fontsize", 8))),
        )


def add_north_arrow(ax, options: dict[str, Any] | None, *, text_options: dict[str, Any] | None = None) -> None:
    opts = as_options(options)
    if not is_enabled(opts, default=False):
        return
    x = float(opts.get("x", 0.92))
    y = float(opts.get("y", 0.86))
    size = float(opts.get("size", 0.10))
    color = resolve_color_name(opts.get("color", "black"))
    style = str(opts.get("style", "arrow")).lower()
    if style == "triangle":
        points = np.array([[x, y + size], [x - size * 0.35, y], [x + size * 0.35, y]])
        ax.add_patch(Polygon(points, closed=True, facecolor=color, edgecolor=color, transform=ax.transAxes, zorder=12))
        ax.text(
            x,
            y + size * 1.08,
            "N",
            transform=ax.transAxes,
            ha="center",
            va="bottom",
            fontweight="bold",
            color=color,
            **text_kwargs(text_options, "north_arrow", fontsize=float(opts.get("fontsize", 12))),
        )
        return
    ax.annotate(
        "N",
        xy=(x, y + size),
        xytext=(x, y),
        xycoords="axes fraction",
        textcoords="axes fraction",
        ha="center",
        va="center",
        fontweight="bold",
        color=color,
        **text_kwargs(text_options, "north_arrow", fontsize=float(opts.get("fontsize", 12))),
        arrowprops={"arrowstyle": str(opts.get("arrowstyle", "-|>")), "linewidth": float(opts.get("linewidth", 1.8)), "color": color},
        zorder=12,
    )


def add_map_notes(
    ax,
    options: dict[str, Any] | Sequence[str] | str | None,
    *,
    text_options: dict[str, Any] | None = None,
) -> None:
    if options is None:
        return
    opts = {"text": options} if isinstance(options, (str, list, tuple)) else as_options(options)
    if not is_enabled(opts, default=True):
        return
    text = opts.get("text", "")
    if isinstance(text, (list, tuple)):
        text = "\n".join(str(item) for item in text)
    text = str(text).strip()
    if not text:
        return
    ax.text(
        float(opts.get("x", 0.01)),
        float(opts.get("y", -0.12)),
        text,
        transform=ax.transAxes,
        ha=str(opts.get("ha", "left")),
        va=str(opts.get("va", "top")),
        color=resolve_color_name(opts.get("color", "0.15")),
        **text_kwargs(text_options, "notes", fontsize=float(opts.get("fontsize", 9))),
    )


def add_dynamic_legend(
    ax,
    options: dict[str, Any] | None,
    *,
    has_base: bool,
    has_major: bool,
    has_highlight: bool,
    line_color: str,
    base_width: float,
    major_width: float,
    text_options: dict[str, Any] | None = None,
) -> None:
    opts = as_options(options)
    if not is_enabled(opts, default=False):
        return
    handles = []
    if has_base:
        handles.append(Line2D([0], [0], color=line_color, linewidth=base_width, label=str(opts.get("base_label", "等值线"))))
    if has_major:
        handles.append(Line2D([0], [0], color=line_color, linewidth=max(major_width, base_width), label=str(opts.get("major_label", "主等值线"))))
    if has_highlight:
        handles.append(Line2D([0], [0], color=line_color, linewidth=max(major_width, base_width) * 1.2, label=str(opts.get("highlight_label", "高亮等值线"))))
    if handles:
        fontsize = get_text_fontsize(text_options, "legend", opts.get("fontsize", 9))
        legend = ax.legend(
            handles=handles,
            loc=str(opts.get("loc", "upper left")),
            title=opts.get("title"),
            frameon=bool(opts.get("frameon", True)),
            fontsize=fontsize,
        )
        family = get_text_font_family(text_options, "legend")
        if family:
            for item in legend.get_texts():
                item.set_fontfamily(family)
            if legend.get_title() is not None:
                legend.get_title().set_fontfamily(family)
        title_fontsize = get_text_fontsize(text_options, "legend_title", opts.get("title_fontsize"))
        if title_fontsize is not None and legend.get_title() is not None:
            legend.get_title().set_fontsize(title_fontsize)


def add_colorbar(
    fig,
    ax,
    mappable,
    *,
    boundaries=None,
    label: str = "value",
    options: dict[str, Any] | None = None,
    text_options: dict[str, Any] | None = None,
):
    opts = as_options(options)
    if not is_enabled(opts, default=True):
        return None
    orientation = str(opts.get("orientation", "vertical"))
    ticks = opts.get("ticks")
    unit = str(opts.get("unit", "")).strip()
    full_label = str(opts.get("label") or label)
    if unit and unit not in full_label:
        full_label = f"{full_label} ({unit})"

    # Use make_axes_locatable so colorbar height matches the plot axes, not the full figure
    if orientation == "vertical":
        divider = make_axes_locatable(ax)
        pad_val = float(opts.get("pad", 0.15))
        width_val = str(opts.get("fraction", "4%"))
        cax = divider.append_axes("right", size=width_val, pad=pad_val)
        kwargs: dict[str, Any] = {"cax": cax, "orientation": orientation, "label": full_label}
    else:
        divider = make_axes_locatable(ax)
        pad_val = float(opts.get("pad", 0.2))
        height_val = str(opts.get("fraction", "4%"))
        cax = divider.append_axes("bottom", size=height_val, pad=pad_val)
        kwargs = {"cax": cax, "orientation": orientation, "label": full_label}

    if boundaries is not None:
        kwargs.update({"boundaries": boundaries, "spacing": "uniform"})
    if ticks not in (None, ""):
        kwargs["ticks"] = [float(value) for value in ticks]
    colorbar = fig.colorbar(mappable, **kwargs)
    tick_fontsize = opts.get("tick_fontsize")
    label_fontsize = opts.get("label_fontsize")
    apply_colorbar_text_style(colorbar, text_options, label_fontsize=label_fontsize, tick_fontsize=tick_fontsize)
    tick_labels = opts.get("tick_labels")
    if tick_labels:
        colorbar.set_ticklabels([str(value) for value in tick_labels])
    return colorbar


def apply_final_map_elements(
    ax,
    *,
    map_frame: dict[str, Any] | None = None,
    coordinate_grid: dict[str, Any] | None = None,
    scale_bar: dict[str, Any] | None = None,
    north_arrow: dict[str, Any] | None = None,
    map_notes: dict[str, Any] | Sequence[str] | str | None = None,
    text_options: dict[str, Any] | None = None,
) -> None:
    apply_coordinate_grid(ax, coordinate_grid, text_options=text_options)
    apply_map_frame(ax, map_frame)
    add_scale_bar(ax, scale_bar, text_options=text_options)
    add_north_arrow(ax, north_arrow, text_options=text_options)
    add_map_notes(ax, map_notes, text_options=text_options)
