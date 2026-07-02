from __future__ import annotations

from importlib import import_module

_EXPORTS = {
    "plot_contour_map": "plotting_functions.plotting.plot_contour_map",
    "plot_contour_values_csv": "plotting_functions.plotting.plot_contour_values_csv",
    "plot_line_csv": "plotting_functions.plotting.plot_line_csv",
    "plot_original_sample_scatter": "plotting_functions.plotting.plot_original_sample_scatter",
    "plot_scatter_values_csv": "plotting_functions.plotting.plot_scatter_values_csv",
    "plot_track_scatter": "plotting_functions.plotting.plot_track_scatter",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(name)
    return getattr(import_module(module_name), name)
