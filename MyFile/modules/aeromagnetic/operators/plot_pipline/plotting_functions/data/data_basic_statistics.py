from __future__ import annotations

from pathlib import Path

import pandas as pd

from plotting_functions.common.models import LoadedDataset
from plotting_functions.common.outputs import ensure_output_dir


def data_basic_statistics(dataset: LoadedDataset, output_dir: str | Path | None = None) -> pd.DataFrame:
    values = pd.to_numeric(dataset.points_frame["value"], errors="coerce").dropna().astype("float64")
    stats = {
        "count": int(values.shape[0]),
        "min": float(values.min()) if not values.empty else None,
        "max": float(values.max()) if not values.empty else None,
        "mean": float(values.mean()) if not values.empty else None,
        "median": float(values.median()) if not values.empty else None,
        "std": float(values.std(ddof=1)) if values.shape[0] > 1 else None,
        "var": float(values.var(ddof=1)) if values.shape[0] > 1 else None,
    }
    result = pd.DataFrame([stats])
    if output_dir is not None:
        target_dir = ensure_output_dir(output_dir)
        result.to_csv(target_dir / "data_basic_statistics.csv", index=False, encoding="utf-8-sig")
    return result
