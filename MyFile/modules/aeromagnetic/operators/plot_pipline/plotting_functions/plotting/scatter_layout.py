from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure


def apply_scatter_frame(ax: Axes, *, linewidth: float = 1.0, color: str = "black") -> None:
    for spine in ax.spines.values():
        spine.set_linewidth(linewidth)
        spine.set_color(color)


def add_north_arrow(
    ax: Axes,
    *,
    x: float = 0.92,
    y: float = 0.92,
    size: float = 0.05,
    color: str = "#0F0202",
    label: str = "N",
    font_size: float = 10.0,
) -> None:
    ax.annotate(
        label,
        xy=(x, y - size * 0.1),
        xycoords="axes fraction",
        ha="center",
        va="bottom",
        fontsize=font_size,
        fontweight="bold",
        color=color,
        annotation_clip=False,
    )
    arrow_x = x
    arrow_bottom = y - size * 0.3
    arrow_top = y + size * 0.7
    ax.annotate(
        "",
        xy=(arrow_x, arrow_top),
        xytext=(arrow_x, arrow_bottom),
        xycoords="axes fraction",
        textcoords="axes fraction",
        arrowprops=dict(arrowstyle="->", lw=2.0, color=color),
        annotation_clip=False,
    )


def add_scale_bar(
    ax: Axes,
    *,
    x: float = 0.15,
    y: float = 0.06,
    length: float = 0.2,
    label: str = "",
    unit: str = "m",
    linewidth: float = 2.0,
    color: str = "#333333",
    font_size: float = 9.0,
) -> None:
    ax.plot(
        [x, x + length],
        [y, y],
        transform=ax.transAxes,
        color=color,
        linewidth=linewidth,
        clip_on=False,
    )
    ax.plot(
        [x, x],
        [y - 0.005, y + 0.005],
        transform=ax.transAxes,
        color=color,
        linewidth=linewidth,
        clip_on=False,
    )
    ax.plot(
        [x + length, x + length],
        [y - 0.005, y + 0.005],
        transform=ax.transAxes,
        color=color,
        linewidth=linewidth,
        clip_on=False,
    )
    text_label = label or f"0  {unit}"
    ax.text(
        x + length / 2,
        y - 0.012,
        text_label,
        transform=ax.transAxes,
        ha="center",
        va="top",
        fontsize=font_size,
        color=color,
        clip_on=False,
    )


def add_notes(
    ax: Axes,
    *,
    text: str = "",
    x: float = 0.02,
    y: float = 0.02,
    font_size: float = 8.0,
    color: str = "#555555",
) -> None:
    if not text:
        return
    ax.text(
        x,
        y,
        text,
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=font_size,
        color=color,
        clip_on=False,
    )


def setup_chinese_font() -> None:
    import matplotlib
    from pathlib import Path
    import platform

    if platform.system() == "Windows":
        candidates = [
            "Microsoft YaHei",
            "SimHei",
            "SimSun",
            "KaiTi",
            "FangSong",
        ]
        for font_name in candidates:
            try:
                matplotlib.font_manager.findfont(font_name, fallback_to_default=False)
                plt.rcParams["font.sans-serif"] = [font_name] + plt.rcParams.get("font.sans-serif", [])
                break
            except Exception:
                continue
    plt.rcParams["axes.unicode_minus"] = False
