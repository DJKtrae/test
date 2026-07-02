from __future__ import annotations

from typing import Any

import numpy as np
from scipy.ndimage import median_filter


def _normalize_kernel_size(value: Any) -> int:
    size = int(value)
    if size <= 0:
        raise ValueError("kernel_size must be greater than 0.")
    if size % 2 == 0:
        raise ValueError("kernel_size must be an odd integer.")
    return size


def apply_median_filter(values: np.ndarray, *, kernel_size: int = 3) -> np.ndarray:
    size = _normalize_kernel_size(kernel_size)
    input_values = np.asarray(values, dtype=float)
    if input_values.ndim != 1:
        raise ValueError("median filter expects a 1D array.")
    return median_filter(input_values, size=size, mode="nearest")
