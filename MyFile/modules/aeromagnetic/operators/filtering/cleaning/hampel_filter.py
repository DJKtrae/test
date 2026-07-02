from __future__ import annotations

from typing import Any

import numpy as np


def _normalize_window_size(value: Any) -> int:
    size = int(value)
    if size <= 0:
        raise ValueError("window_size must be greater than 0.")
    if size % 2 == 0:
        raise ValueError("window_size must be an odd integer.")
    return size


def apply_hampel_filter(
    values: np.ndarray,
    *,
    window_size: int = 5,
    n_sigmas: float = 3.0,
) -> tuple[np.ndarray, dict[str, Any]]:
    size = _normalize_window_size(window_size)
    threshold_scale = float(n_sigmas)
    if threshold_scale <= 0:
        raise ValueError("n_sigmas must be greater than 0.")

    input_values = np.asarray(values, dtype=float)
    if input_values.ndim != 1:
        raise ValueError("hampel filter expects a 1D array.")

    radius = size // 2
    result = input_values.copy()
    replaced_count = 0

    for index, value in enumerate(input_values):
        start = max(0, index - radius)
        end = min(input_values.size, index + radius + 1)
        window = input_values[start:end]
        finite = window[np.isfinite(window)]
        if finite.size == 0 or not np.isfinite(value):
            continue

        median = float(np.median(finite))
        mad = float(np.median(np.abs(finite - median)))
        if mad == 0:
            is_outlier = value != median
        else:
            sigma = 1.4826 * mad
            is_outlier = abs(value - median) > threshold_scale * sigma

        if is_outlier:
            result[index] = median
            replaced_count += 1

    return result, {
        "method": "hampel",
        "window_size": size,
        "n_sigmas": threshold_scale,
        "replaced_count": replaced_count,
    }
