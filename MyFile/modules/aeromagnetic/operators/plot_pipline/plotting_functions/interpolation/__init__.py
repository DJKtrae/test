from __future__ import annotations

from collections.abc import Callable
from typing import Any

from plotting_functions.common.models import GridResult, LoadedDataset

from .cubic_interpolation import cubic_interpolation
from .idw_interpolation import idw_interpolation
from .kriging_interpolation import OrdinaryKriging, kriging_interpolation
from .mesh_generation import mesh_generation
from .spl_interpolation import spl_interpolation

InterpolationFunction = Callable[..., GridResult]

_INTERPOLATORS: dict[str, InterpolationFunction] = {
    "cubic": cubic_interpolation,
    "idw": idw_interpolation,
    "kriging": kriging_interpolation,
    "spl": spl_interpolation,
}


def supported_interpolation_methods() -> list[dict[str, str]]:
    methods = [
        {"value": "cubic", "label": "Cubic"},
        {"value": "idw", "label": "IDW"},
        {"value": "spl", "label": "SPL"},
    ]
    if OrdinaryKriging is not None:
        methods.insert(2, {"value": "kriging", "label": "Kriging"})
    return methods


def get_interpolation_function(method: str) -> InterpolationFunction:
    normalized_method = method.strip().lower()
    if normalized_method == "kriging" and OrdinaryKriging is None:
        raise ValueError("Kriging interpolation is unavailable because pykrige is not installed.")
    try:
        return _INTERPOLATORS[normalized_method]
    except KeyError as exc:
        raise ValueError(f"Unsupported interpolation method: {method}") from exc


def run_interpolation(
    method: str,
    dataset: LoadedDataset,
    **kwargs: Any,
) -> GridResult:
    interpolator = get_interpolation_function(method)
    return interpolator(dataset, **kwargs)


__all__ = [
    "mesh_generation",
    "cubic_interpolation",
    "kriging_interpolation",
    "idw_interpolation",
    "spl_interpolation",
    "supported_interpolation_methods",
    "get_interpolation_function",
    "run_interpolation",
]
