from __future__ import annotations

import argparse
import json
import sys
import traceback
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


TOOL_VERSION = "v0.1.0"
MODULE_ROOT = Path(__file__).resolve().parents[2]
OPERATOR_ROOT = MODULE_ROOT / "operators" / "plot_pipline"


def load_job_json(path: str | Path) -> dict[str, Any]:
    file_path = Path(path).resolve()
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return json.loads(file_path.read_text(encoding=encoding))
        except Exception:
            continue
    return json.loads(file_path.read_text())


def run_job(job_or_path: dict[str, Any] | str | Path) -> dict[str, Any]:
    job = load_job_json(job_or_path) if isinstance(job_or_path, (str, Path)) else dict(job_or_path)
    with plotting_operator_path():
        from plotting_functions.pipeline.run_from_json import run_pipeline_job

        result = run_pipeline_job(job)

    payload = result if isinstance(result, dict) else summarize_context(result)
    payload = dict(payload)
    payload.setdefault("status", "success")
    payload["tool"] = "plotting"
    payload["tool_version"] = TOOL_VERSION
    payload.setdefault("error_code", None)
    return payload


@contextmanager
def plotting_operator_path() -> Iterator[Path]:
    clear_plotting_functions_modules()
    root_text = str(OPERATOR_ROOT)
    inserted = False
    if root_text not in sys.path:
        sys.path.insert(0, root_text)
        inserted = True
    try:
        yield OPERATOR_ROOT
    finally:
        if inserted:
            try:
                sys.path.remove(root_text)
            except ValueError:
                pass


def clear_plotting_functions_modules() -> None:
    for name in list(sys.modules):
        if name == "plotting_functions" or name.startswith("plotting_functions."):
            del sys.modules[name]


def summarize_context(context: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "task": getattr(context, "task_name", None),
        "output_dir": str(getattr(context, "output_dir", "")),
        "inputs": dict(getattr(context, "inputs", {}) or {}),
        "options": dict(getattr(context, "options", {}) or {}),
        "outputs": dict(getattr(context, "outputs", {}) or {}),
    }
    data_artifacts = getattr(context, "data_artifacts", None)
    if data_artifacts is not None:
        payload["data"] = {
            "rows": int(len(data_artifacts.extracted_values)),
            "columns": list(data_artifacts.standardized_frame.columns),
        }
    grid_result = getattr(context, "grid_result", None)
    if grid_result is not None:
        payload["grid"] = {
            "method": grid_result.method,
            "rows": int(len(grid_result.grid_frame)),
            "output_path": str(grid_result.output_path) if grid_result.output_path is not None else None,
        }
    plot_result = getattr(context, "plot_result", None)
    if plot_result is not None:
        if isinstance(plot_result, dict):
            payload["plot"] = plot_result
        else:
            payload["plot"] = {
                "task_name": getattr(plot_result, "task_name", None),
                "image_path": str(getattr(plot_result, "image_path", "")),
                "metadata": getattr(plot_result, "metadata", {}),
            }
    plot_task = getattr(context, "plot_task", None)
    if plot_task is not None:
        payload["plot_task"] = plot_task
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run aeromagnetic plotting task from JSON.")
    parser.add_argument("--job", required=True, help="Path to plotting JSON job.")
    args = parser.parse_args()
    try:
        payload = run_job(args.job)
    except Exception as exc:
        payload = {
            "status": "failed",
            "tool": "plotting",
            "tool_version": TOOL_VERSION,
            "task": None,
            "job": str(Path(args.job).resolve()),
            "error_code": exc.__class__.__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(limit=8),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        raise SystemExit(1) from exc
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
