from __future__ import annotations

from typing import Any

import numpy as np


def _fill_nan_linear(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    finite_mask = np.isfinite(values)
    if finite_mask.all():
        return values.copy(), finite_mask
    if not finite_mask.any():
        return values.copy(), finite_mask

    indices = np.arange(values.size)
    filled = values.copy()
    filled[~finite_mask] = np.interp(indices[~finite_mask], indices[finite_mask], values[finite_mask])
    return filled, finite_mask


def apply_wavelet_denoise(
    values: np.ndarray,
    *,
    wavelet: str = "db4",
    level: int | None = None,
    threshold_scale: float = 1.0,
    mode: str = "soft",
) -> tuple[np.ndarray, dict[str, Any]]:
    try:
        import pywt
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "PyWavelets is required for cleaning/wavelet_denoise. Install the 'pywt' package or choose another filter method."
        ) from exc

    input_values = np.asarray(values, dtype=float)
    if input_values.ndim != 1:
        raise ValueError("wavelet denoise expects a 1D array.")
    if input_values.size < 4:
        return input_values.copy(), {"method": "wavelet_denoise", "applied": False, "reason": "input too short"}

    scale = float(threshold_scale)
    if scale <= 0:
        raise ValueError("threshold_scale must be greater than 0.")

    filled, finite_mask = _fill_nan_linear(input_values)
    coeffs = pywt.wavedec(filled, wavelet=wavelet, level=level, mode="symmetric")
    detail = coeffs[-1]
    sigma = float(np.median(np.abs(detail - np.median(detail))) / 0.6745) if detail.size else 0.0
    threshold = scale * sigma * np.sqrt(2.0 * np.log(input_values.size))

    denoised_coeffs = [coeffs[0]]
    denoised_coeffs.extend(pywt.threshold(coeff, threshold, mode=mode) for coeff in coeffs[1:])
    reconstructed = pywt.waverec(denoised_coeffs, wavelet=wavelet, mode="symmetric")[: input_values.size]
    reconstructed[~finite_mask] = np.nan

    return reconstructed, {
        "method": "wavelet_denoise",
        "wavelet": wavelet,
        "level": len(coeffs) - 1 if level is None else level,
        "threshold": threshold,
        "threshold_scale": scale,
        "mode": mode,
    }
