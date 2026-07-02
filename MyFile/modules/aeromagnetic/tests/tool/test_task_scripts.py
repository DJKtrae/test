from __future__ import annotations


def test_three_tool_scripts_are_importable() -> None:
    from modules.aeromagnetic.tools.filtering.run_from_json import run_job as run_filtering
    from modules.aeromagnetic.tools.interpolation.run_from_json import run_job as run_interpolation
    from modules.aeromagnetic.tools.plotting.run_from_json import run_job as run_plotting

    assert callable(run_filtering)
    assert callable(run_interpolation)
    assert callable(run_plotting)
