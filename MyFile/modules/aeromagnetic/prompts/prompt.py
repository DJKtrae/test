from __future__ import annotations

from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
DEERFLOW_PROMPT_PATH = MODULE_ROOT / "prompts" / "deerflow" / "aeromagnetic_plotter_prompt.md"


def render_capability_prompt() -> str:
    return (
        "Aeromagnetic module capabilities are defined by workflow, skill and "
        "tool YAML files under modules/aeromagnetic. Operators are internal "
        "and must not be exposed directly."
    )


def render_deerflow_plotter_prompt() -> str:
    return DEERFLOW_PROMPT_PATH.read_text(encoding="utf-8")
