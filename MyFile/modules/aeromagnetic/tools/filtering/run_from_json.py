from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from modules.aeromagnetic.operators.filtering.facade import run_filter as run_operator_filter
from modules.aeromagnetic.operators.filtering.facade import run_filter_job as run_operator_filter_job


TOOL_VERSION = "v0.1.0"


def run_job(job_path: str | Path) -> dict[str, Any]:
    summary = run_operator_filter_job(job_path)
    return {
        "status": "success",
        "tool": "filtering",
        "tool_version": TOOL_VERSION,
        "task": "filtering_job",
        "input": summary.get("input"),
        "output": summary.get("output"),
        "row_count": summary.get("row_count"),
        "mode": summary.get("mode"),
        "data_kind": summary.get("data_kind"),
        "filtered_columns": summary.get("filtered_columns"),
        "steps": summary.get("steps", []),
        "provenance": {
            "job": summary.get("job"),
            "input_file": summary.get("input"),
            "output_file": summary.get("output"),
            "tool_version": TOOL_VERSION,
        },
        "error_code": None,
    }


def run_filter(
    data: pd.DataFrame | np.ndarray,
    *,
    category: str,
    method: str,
    options: dict[str, Any] | None = None,
    value_col: str = "value",
) -> dict[str, Any]:
    result = run_operator_filter(
        data,
        category=category,
        method=method,
        options=options,
        value_col=value_col,
    )
    return {
        "status": "success",
        "tool": "filtering",
        "tool_version": TOOL_VERSION,
        "data": result.data,
        "metadata": result.metadata,
        "error_code": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run aeromagnetic filtering task from JSON.")
    parser.add_argument("--job", required=True, help="Path to filtering JSON job.")
    args = parser.parse_args()
    print(json.dumps(run_job(args.job), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
