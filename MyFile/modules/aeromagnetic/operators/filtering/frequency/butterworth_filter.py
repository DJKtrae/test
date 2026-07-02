from __future__ import annotations

from typing import Any

import numpy as np
from scipy.signal import butter, filtfilt


def apply_butterworth_filter(
    values: np.ndarray,
    *,
    filter_type: str,
    cutoff: float | list[float] | tuple[float, float],
    sample_rate: float,
    order: int = 4,
) -> tuple[np.ndarray, dict[str, Any]]:
    input_values = np.asarray(values, dtype=float)
    if input_values.ndim != 1:
        raise ValueError("butterworth filter expects a 1D array.")

    normalized_type = str(filter_type).strip().lower()
    if normalized_type not in {"lowpass", "highpass", "bandpass"}:
        raise ValueError("filter_type must be lowpass, highpass, or bandpass.")

    normalized_sample_rate = float(sample_rate)
    if normalized_sample_rate <= 0:
        raise ValueError("sample_rate must be greater than 0.")
    normalized_order = int(order)
    if normalized_order <= 0:
        raise ValueError("order must be greater than 0.")

    nyquist = 0.5 * normalized_sample_rate
    if normalized_type == "bandpass":
        low, high = [float(item) for item in cutoff]
        if not 0 < low < high < nyquist:
            raise ValueError("bandpass cutoff must satisfy 0 < low < high < Nyquist.")
        wn: float | list[float] = [low / nyquist, high / nyquist]
        btype = "bandpass"
    else:
        single_cutoff = float(cutoff)
        if not 0 < single_cutoff < nyquist:
            raise ValueError("cutoff must satisfy 0 < cutoff < Nyquist.")
        wn = single_cutoff / nyquist
        btype = "lowpass" if normalized_type == "lowpass" else "highpass"

    b, a = butter(normalized_order, wn, btype=btype)
    result = filtfilt(b, a, input_values)
    return result, {
        "method": "butterworth",
        "filter_type": normalized_type,
        "cutoff": cutoff,
        "sample_rate": normalized_sample_rate,
        "order": normalized_order,
    }
