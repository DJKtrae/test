---
name: Plot_pipline
description: 航磁 JSON 绘图编排。用于 data_extract、plot_contour_map、plot_scatter_values、plot_track_scatter、plot_original_sample_scatter、plot_line 和多批次绘图。
---

# Plot_pipline Skill

短入口优先。只有样式细节、复杂任务或失败定位不够时，才读 `references/FULL.md`。

默认先读 CSV 前 1-3 行确认列名；直接写需要的 JSON job；工具调用保持 `compact=true, debug=false`；失败后才读 `references/FULL.md` 或开 debug；最终只报输出路径。

## 适用任务

- 原始表字段提取：`data_extract`。
- 已有网格 CSV 画等值线：`plot_contour_map`。
- 三列点数据数值散点：`plot_scatter_values`。
- 标准化表点位/轨迹：`plot_track_scatter`、`plot_original_sample_scatter`。
- 折线图：`plot_line`。
- 多文件/多批次叠加：`plot_multi_batch_scatter`，复杂时也可转 `scatter-muti`。

## 前置条件

- 相对路径从 `modules/aeromagnetic` 目录解析。
- 静态图输出只写 `outputs.png`；多格式写 `options.image_formats`。
- 不要写 `outputs.svg`、`outputs.pdf`、`outputs.jpg`、`outputs.jpeg` 或 `outputs.image_formats`。
- 先看表头再填 `x/y/value` 字段，值列不明确时让用户选。

## 调用 tools

从 `modules/aeromagnetic` 目录运行：

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job <job.json>
```

DeerFlow 中优先创建 job 后调用 `aeromagnetic_plot`。

## 模板 JSON 使用方式

| 需求判断 | task | 模板 |
| --- | --- | --- |
| 字段提取 | `data_extract` | `modules/aeromagnetic/tools/plotting/examples/data-extract-preview.json` |
| 等值线预览/完整版 | `plot_contour_map` | `modules/aeromagnetic/tools/plotting/examples/plot-contour-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-contour-full.json` |
| 数值散点预览/完整版 | `plot_scatter_values` | `modules/aeromagnetic/tools/plotting/examples/plot-scatter-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-scatter-full.json` |
| 折线预览/完整版 | `plot_line` | `modules/aeromagnetic/tools/plotting/examples/plot-line-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-line-full.json` |
| 轨迹点预览/完整版 | `plot_track_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-track-scatter-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-track-scatter-full.json` |
| 原始样点预览/完整版 | `plot_original_sample_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-original-sample-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-original-sample-full.json` |
| 多批次预览/完整版 | `plot_multi_batch_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-full.json` |

最小等值线 job：

```json
{
  "task": "plot_contour_map",
  "inputs": {"grid_csv": "Input/hc_grid.csv"},
  "outputs": {"png": "Output/aeromagnetic_tools/plotting/contour_preview.png"},
  "options": {
    "x_col": "x",
    "y_col": "y",
    "value_col": "value",
    "fill_levels": {"level_count": 10},
    "layout": {"dpi": 120},
    "image_formats": ["png"]
  }
}
```

最小数值散点 job：

```json
{
  "task": "plot_scatter_values",
  "inputs": {"values_csv": "Input/hc.csv"},
  "outputs": {"png": "Output/aeromagnetic_tools/plotting/scatter_preview.png"},
  "options": {
    "x_col": "x",
    "y_col": "y",
    "value_col": "plot_value",
    "value_mapping": "color",
    "point_size": 7,
    "alpha": 0.82,
    "image_formats": ["png"],
    "dpi": 120
  }
}
```

MagDC 快速散点：

```json
{
  "task": "plot_scatter_values",
  "inputs": {"values_csv": "/home/djk/桌面/AgentA/Indata /MagDC_提取_X_Y_MagDC.csv"},
  "outputs": {"png": "Output/deerflow_test/magdc_scatter_preview.png"},
  "options": {"x_col": "X", "y_col": "Y", "value_col": "MagDC", "value_mapping": "color", "image_formats": ["png"], "dpi": 120}
}
```

## 参数来源

- 路径、坐标列和值列来自用户数据和表头。
- 预览用 `dpi: 120`；最终图通常用 `layout.dpi: 300` 或 `dpi: 300`，按模板所在任务字段为准。
- 等值线图直接接插值输出 grid CSV；原始点表需要先插值，不要硬画等值线。

## 跳过条件

- 用户只要求点到网格插值：转 `interpolation-json`。
- 用户只要求滤波：转 `Filtering-skills`。
- 多文件叠加任务复杂时：转 `scatter-muti`。

## 人工确认点

- 多个航磁值列同时存在时，让用户选。
- 用户要求改变配色时再改 colormap；不要仅凭 `MagDC` 等名字自作主张。
- 最终图尺寸、DPI、分级数和是否导出 SVG/PDF 需要按用户要求确认。

## 失败处理

- 缺列：重新读表头，修正 `x_col/y_col/value_col` 或 `x_field/y_field/value_field`。
- 输出键错误：改回 `outputs.png` + `options.image_formats`。
- 相对路径找不到：确认 cwd 是 `modules/aeromagnetic`。
- 完整样式和历史规则读 `references/FULL.md`。

## 输出格式

返回时只报告：

- `task`
- `status`
- `outputs` 或 `output_dir`
- 输入路径
- 关键字段和 DPI/分级数
- 错误摘要

## 测试样例

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job tools/plotting/examples/data-extract-preview.json
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job tools/plotting/examples/plot-contour-preview.json
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job tools/plotting/examples/plot-contour-full.json
```

## 不应该包含

- 数据库操作细节。
- 页面渲染逻辑。
