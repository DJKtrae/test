from __future__ import annotations

from typing import Any

import numpy as np


def _normalize_kernel_size(value: Any) -> int:
    size = int(value)
    if size <= 0:
        raise ValueError("kernel_size must be greater than 0.")
    if size % 2 == 0:
        raise ValueError("kernel_size must be an odd integer.")
    return size


def apply_median_grid_filter(values: np.ndarray, *, kernel_size: int = 3) -> tuple[np.ndarray, dict[str, Any]]:
    size = _normalize_kernel_size(kernel_size)
    input_values = np.asarray(values, dtype=float)
    if input_values.ndim != 2:
        raise ValueError("median grid filter expects a 2D array.")

    radius = size // 2
    padded = np.pad(input_values, radius, mode="edge")
    result = np.full(input_values.shape, np.nan, dtype=float)

    for row in range(input_values.shape[0]):
        for col in range(input_values.shape[1]):
            window = padded[row : row + size, col : col + size]
            finite = window[np.isfinite(window)]
            if finite.size > 0:
                result[row, col] = float(np.median(finite))

    return result, {"method": "median_grid", "kernel_size": size}
