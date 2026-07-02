"""DeerFlow tool wrappers for the local aeromagnetic module."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from langchain.tools import tool

MODULE_ROOT = Path("/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic")
PYTHONPATH_ROOT = MODULE_ROOT.parents[1]
PYTHON = Path("/home/djk/miniconda3/bin/python")
MODULE_MOUNT_ROOT = Path("/mnt/agent-a/deerflow/MyFile/modules/aeromagnetic")


def _resolve_job_path(job_path: str) -> Path:
    path = Path(job_path).expanduser()
    if path.is_absolute():
        try:
            path = MODULE_ROOT / path.relative_to(MODULE_MOUNT_ROOT)
        except ValueError:
            pass
    if not path.is_absolute():
        path = MODULE_ROOT / path
    path = path.resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Job file not found: {path}")
    return path


_COMPACT_KEYS = {
    "status",
    "task",
    "mode",
    "method",
    "rows",
    "row_count",
    "input_rows",
    "output_rows",
    "grid_rows",
    "vmin",
    "vmax",
    "min",
    "max",
    "level_count",
    "dpi",
}


def _load_job(job_path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(job_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _collect_paths(value: Any) -> list[str]:
    paths: list[str] = []
    if isinstance(value, str):
        if any(token in value.lower() for token in ("/", ".csv", ".png", ".json", ".svg", ".pdf", ".jpg", ".jpeg")):
            paths.append(value)
    elif isinstance(value, dict):
        for child in value.values():
            paths.extend(_collect_paths(child))
    elif isinstance(value, list):
        for child in value:
            paths.extend(_collect_paths(child))
    return paths


def _pluck_compact(value: Any, out: dict[str, Any]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in _COMPACT_KEYS and key not in out:
                out[key] = child
            _pluck_compact(child, out)
    elif isinstance(value, list):
        for child in value:
            _pluck_compact(child, out)


def _compact_payload(
    *,
    job_path: Path,
    runner: Path,
    returncode: int,
    summary: Any | None,
    stdout: str,
    stderr: str,
) -> dict[str, Any]:
    job = _load_job(job_path)
    compact: dict[str, Any] = {
        "status": "success" if returncode == 0 else "failed",
        "returncode": returncode,
        "job": str(job_path),
        "runner": runner.name,
    }
    if isinstance(job.get("task"), str):
        compact["task"] = job["task"]
    if isinstance(job.get("mode"), str):
        compact["mode"] = job["mode"]
    if isinstance(job.get("method"), str):
        compact["method"] = job["method"]

    if isinstance(summary, dict):
        _pluck_compact(summary, compact)
        output_paths = _collect_paths(summary.get("outputs")) or _collect_paths(summary.get("output"))
        if output_paths:
            compact["outputs"] = output_paths[:8]

    job_outputs = _collect_paths(job.get("outputs")) or _collect_paths(job.get("output"))
    if job_outputs and "outputs" not in compact:
        compact["outputs"] = job_outputs[:8]

    job_inputs = _collect_paths(job.get("inputs")) or _collect_paths(job.get("input")) or _collect_paths(job.get("input_csv"))
    if job_inputs:
        compact["inputs"] = job_inputs[:8]

    if returncode != 0:
        compact["error_code"] = "AEROMAGNETIC_TOOL_FAILED"
        err = (stderr or stdout).strip()
        if err:
            # Return the last non-empty line by default; full traceback is available with debug=true.
            compact["error"] = [line for line in err.splitlines() if line.strip()][-1][:800]
    return compact


def _run_runner(runner: Path, job_path: str, *, compact: bool = True, debug: bool = False) -> str:
    if not MODULE_ROOT.is_dir():
        raise FileNotFoundError(f"Aeromagnetic module not found: {MODULE_ROOT}")
    if not PYTHON.is_file():
        raise FileNotFoundError(f"Miniconda Python not found: {PYTHON}")

    resolved_job = _resolve_job_path(job_path)
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        str(PYTHONPATH_ROOT)
        if not existing_pythonpath
        else f"{PYTHONPATH_ROOT}{os.pathsep}{existing_pythonpath}"
    )

    proc = subprocess.run(
        [str(PYTHON), str(runner), "--job", str(resolved_job)],
        cwd=str(MODULE_ROOT),
        env=env,
        text=True,
        capture_output=True,
        timeout=900,
        check=False,
    )

    summary: Any | None = None
    payload: dict[str, object] = {
        "job": str(resolved_job),
        "module_root": str(MODULE_ROOT),
        "returncode": proc.returncode,
    }
    if proc.stdout.strip():
        try:
            summary = json.loads(proc.stdout)
            payload["summary"] = summary
        except json.JSONDecodeError:
            payload["stdout"] = proc.stdout[-12000:]
    if proc.stderr.strip() and debug:
        payload["stderr"] = proc.stderr[-12000:]
    if proc.returncode != 0:
        payload.setdefault("error_code", "AEROMAGNETIC_TOOL_FAILED")

    if compact and not debug:
        payload = _compact_payload(
            job_path=resolved_job,
            runner=runner,
            returncode=proc.returncode,
            summary=summary,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )
    return json.dumps(payload, ensure_ascii=False, indent=None if compact and not debug else 2)


@tool("aeromagnetic_plot", parse_docstring=True)
def aeromagnetic_plot_tool(job_path: str, compact: bool = True, debug: bool = False) -> str:
    """Run a JSON-driven aeromagnetic plotting job from the registered local module.

    Use this after creating or selecting a plotting JSON job for contour maps,
    scatter plots, track plots, line charts, original sample plots, data
    extraction, or multi-batch plots. The module stays at
    /home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic.

    Args:
        job_path: Absolute job JSON path, or a path relative to the aeromagnetic module root.
        compact: Return a short status/path summary. Keep true unless full output is needed.
        debug: Include full runner stdout/stderr details for troubleshooting.
    """
    return _run_runner(MODULE_ROOT / "tools/plotting/run_from_json.py", job_path, compact=compact, debug=debug)


@tool("aeromagnetic_filter", parse_docstring=True)
def aeromagnetic_filter_tool(job_path: str, compact: bool = True, debug: bool = False) -> str:
    """Run a JSON-driven aeromagnetic filtering job from the registered local module.

    Use this after creating or selecting a filtering JSON job for median,
    Hampel, value range, wavelet, Savitzky-Golay, Butterworth, Gaussian grid,
    or median grid filtering.

    Args:
        job_path: Absolute job JSON path, or a path relative to the aeromagnetic module root.
        compact: Return a short status/path summary. Keep true unless full output is needed.
        debug: Include full runner stdout/stderr details for troubleshooting.
    """
    return _run_runner(MODULE_ROOT / "tools/filtering/run_from_json.py", job_path, compact=compact, debug=debug)


@tool("aeromagnetic_interpolate", parse_docstring=True)
def aeromagnetic_interpolate_tool(job_path: str, compact: bool = True, debug: bool = False) -> str:
    """Run a JSON-driven aeromagnetic interpolation job from the registered local module.

    Use this after creating or selecting an interpolation JSON job for CSV
    point-to-grid interpolation using IDW, cubic, SPL, or kriging.

    Args:
        job_path: Absolute job JSON path, or a path relative to the aeromagnetic module root.
        compact: Return a short status/path summary. Keep true unless full output is needed.
        debug: Include full runner stdout/stderr details for troubleshooting.
    """
    return _run_runner(MODULE_ROOT / "tools/interpolation/run_from_json.py", job_path, compact=compact, debug=debug)
