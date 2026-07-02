from __future__ import annotations

from typing import Any

import numpy as np
from scipy.ndimage import gaussian_filter


def apply_gaussian_grid_filter(values: np.ndarray, *, sigma: float = 1.0) -> tuple[np.ndarray, dict[str, Any]]:
    normalized_sigma = float(sigma)
    if normalized_sigma <= 0:
        raise ValueError("sigma must be greater than 0.")

    input_values = np.asarray(values, dtype=float)
    if input_values.ndim != 2:
        raise ValueError("gaussian grid filter expects a 2D array.")

    valid_mask = np.isfinite(input_values)
    if not valid_mask.any():
        return input_values.copy(), {"method": "gaussian_grid", "sigma": normalized_sigma}

    filled = np.where(valid_mask, input_values, 0.0)
    smoothed_values = gaussian_filter(filled, sigma=normalized_sigma, mode="nearest")
    smoothed_weights = gaussian_filter(valid_mask.astype(float), sigma=normalized_sigma, mode="nearest")
    result = np.full(input_values.shape, np.nan, dtype=float)
    np.divide(smoothed_values, smoothed_weights, out=result, where=smoothed_weights > 0)
    result[~valid_mask] = np.nan
    return result, {"method": "gaussian_grid", "sigma": normalized_sigma}
