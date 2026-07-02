from __future__ import annotations

from typing import Any

import numpy as np
from scipy.signal import savgol_filter


def _normalize_window_length(value: Any) -> int:
    length = int(value)
    if length <= 0:
        raise ValueError("window_length must be greater than 0.")
    if length % 2 == 0:
        raise ValueError("window_length must be an odd integer.")
    return length


def apply_savgol_filter(values: np.ndarray, *, window_length: int = 7, polyorder: int = 2) -> np.ndarray:
    input_values = np.asarray(values, dtype=float)
    if input_values.ndim != 1:
        raise ValueError("savgol filter expects a 1D array.")

    length = _normalize_window_length(window_length)
    order = int(polyorder)
    if order < 0 or order >= length:
        raise ValueError("polyorder must be non-negative and smaller than window_length.")
    if input_values.size < length:
        raise ValueError("input length must be at least window_length.")

    return savgol_filter(input_values, window_length=length, polyorder=order, mode="interp")
