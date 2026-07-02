from __future__ import annotations

from importlib import import_module

from .common.models import GridResult, LevelResult, LoadedDataset, PlotResult
from .data.data_basic_statistics import data_basic_statistics
from .data.load_data import load_data
from .levels.color_level_cumulative_freq import color_level_cumulative_freq
from .levels.color_level_log_interval import color_level_log_interval
from .levels.color_level_manual import color_level_manual
from .plotting import (
    plot_contour_map,
    plot_contour_values_csv,
)

_LAZY_EXPORTS = {
    "mesh_generation": "plotting_functions.interpolation",
    "cubic_interpolation": "plotting_functions.interpolation",
    "kriging_interpolation": "plotting_functions.interpolation",
    "idw_interpolation": "plotting_functions.interpolation",
    "spl_interpolation": "plotting_functions.interpolation",
    "supported_interpolation_methods": "plotting_functions.interpolation",
    "get_interpolation_function": "plotting_functions.interpolation",
    "run_interpolation": "plotting_functions.interpolation",
}


def __getattr__(name: str):
    module_name = _LAZY_EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(module_name), name)
    globals()[name] = value
    return value


__all__ = [
    "LoadedDataset",
    "GridResult",
    "LevelResult",
    "PlotResult",
    "load_data",
    "data_basic_statistics",
    "mesh_generation",
    "cubic_interpolation",
    "kriging_interpolation",
    "idw_interpolation",
    "spl_interpolation",
    "supported_interpolation_methods",
    "get_interpolation_function",
    "run_interpolation",
    "color_level_cumulative_freq",
    "color_level_log_interval",
    "color_level_manual",
    "plot_contour_map",
    "plot_contour_values_csv",
]
