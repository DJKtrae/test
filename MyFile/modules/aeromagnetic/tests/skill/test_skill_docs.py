from __future__ import annotations

from pathlib import Path
import json


MODULE_ROOT = Path(__file__).resolve().parents[2]


REQUIRED_SECTIONS = [
    "## 适用任务",
    "## 前置条件",
    "## 调用 tools",
    "## 模板 JSON 使用方式",
    "## 参数来源",
    "## 跳过条件",
    "## 人工确认点",
    "## 失败处理",
    "## 输出格式",
    "## 测试样例",
    "## 不应该包含",
]


def test_skill_docs_are_orchestration_focused() -> None:
    for path in (MODULE_ROOT / "skills").glob("*/SKILL.md"):
        text = path.read_text(encoding="utf-8")
        for section in REQUIRED_SECTIONS:
            assert section in text, f"{path} missing {section}"
        forbidden = ["数据库操作细节。", "页面渲染逻辑。"]
        for phrase in forbidden:
            assert phrase in text


def test_workflow_references_three_json_tool_scripts() -> None:
    text = (MODULE_ROOT / "workflows" / "aeromagnetic_processing_v1.yaml").read_text(encoding="utf-8")
    assert "modules/aeromagnetic/tools/filtering/run_from_json.py" in text
    assert "modules/aeromagnetic/tools/interpolation/run_from_json.py" in text
    assert "modules/aeromagnetic/tools/plotting/run_from_json.py" in text


def test_workflow_templates_cover_core_task_routes() -> None:
    workflow_path = MODULE_ROOT / "workflows" / "aeromagnetic_processing_v1.yaml"
    text = workflow_path.read_text(encoding="utf-8")
    expected_ids = {
        "series_filter_only",
        "grid_filter_only",
        "interpolation_only",
        "filter_then_interpolate",
        "interpolate_then_grid_filter",
        "raw_original_sample_plot",
        "raw_track_plot",
        "multi_flight_plot",
        "grid_contour_plot",
        "filter_interpolate_contour",
        "line_plot",
    }
    for template_id in expected_ids:
        assert f"id: {template_id}" in text

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("tool: modules/", "job_example: modules/", "- modules/")):
            path_text = stripped.split(":", 1)[1].strip() if ":" in stripped else stripped.removeprefix("-").strip()
            assert (MODULE_ROOT.parents[1] / path_text).exists(), f"workflow references missing path {path_text}"


def test_skill_docs_describe_template_json_usage() -> None:
    expected_refs = {
        "Plot_pipline": [
            "modules/aeromagnetic/tools/plotting/examples/data-extract-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-contour-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-contour-full.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-scatter-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-scatter-full.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-line-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-line-full.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-track-scatter-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-track-scatter-full.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-original-sample-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-original-sample-full.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-full.json",
        ],
        "scatter-muti": [
            "modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-preview.json",
            "modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-full.json",
            "modules/aeromagnetic/tools/plotting/run_from_json.py",
        ],
        "Filtering-skills": [
            "modules/aeromagnetic/tools/filtering/examples/filter-series-median.json",
            "modules/aeromagnetic/tools/filtering/examples/filter-grid-gaussian.json",
        ],
        "interpolation-json": [
            "modules/aeromagnetic/tools/interpolation/examples/interpolate-hc-single.json",
            "modules/aeromagnetic/tools/interpolation/examples/interpolate-hc-all.json",
        ],
    }

    for skill_name, refs in expected_refs.items():
        text = (MODULE_ROOT / "skills" / skill_name / "SKILL.md").read_text(encoding="utf-8")
        for ref in refs:
            assert ref in text, f"{skill_name} missing template reference {ref}"


def test_module_skill_docs_do_not_use_legacy_template_library() -> None:
    legacy_refs = [
        "skills/Plot_pipline/examples/jobs",
        "skills/scatter-muti/examples/jobs",
        "skills/Filtering-skills/examples/jobs",
        "旧 `skills/",
    ]

    for path in (MODULE_ROOT / "skills").glob("*/SKILL.md"):
        text = path.read_text(encoding="utf-8")
        for ref in legacy_refs:
            assert ref not in text, f"{path} still references legacy template library {ref}"


def test_plotting_templates_use_complete_scale_bar_interface() -> None:
    required_scale_bar_keys = {
        "enabled",
        "length",
        "unit",
        "label",
        "x_fraction",
        "y_fraction",
        "linewidth",
        "tick_linewidth",
        "tick_height_fraction",
        "label_offset_fraction",
        "numeric_label_offset_fraction",
        "color",
    }

    for path in (MODULE_ROOT / "tools" / "plotting" / "examples").glob("*.json"):
        job = json.loads(path.read_text(encoding="utf-8"))
        scale_bar = (((job.get("options") or {}).get("map_elements") or {}).get("scale_bar"))
        if scale_bar is None:
            continue
        missing = required_scale_bar_keys.difference(scale_bar)
        assert not missing, f"{path} scale_bar missing keys: {sorted(missing)}"
        assert "height_fraction" not in scale_bar
