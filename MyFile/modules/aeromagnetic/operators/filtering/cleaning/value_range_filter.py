from __future__ import annotations

import pandas as pd


def filter_value_range(
    frame: pd.DataFrame,
    value_col: str = "value",
    *,
    min_value: float | None = None,
    max_value: float | None = None,
) -> pd.DataFrame:
    if value_col not in frame.columns:
        raise ValueError(f"value column not found: {value_col}")

    filtered = frame
    if min_value is not None:
        filtered = filtered[filtered[value_col] >= float(min_value)]
    if max_value is not None:
        filtered = filtered[filtered[value_col] <= float(max_value)]
    return filtered.copy()
