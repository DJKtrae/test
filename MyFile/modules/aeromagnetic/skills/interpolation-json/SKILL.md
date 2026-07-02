---
name: interpolation-json
description: 航磁点数据到规则网格 CSV 的 JSON 插值编排。用于 single/custom/all 模式，以及 cubic、idw、kriging、spl 等插值方法。
---

# Interpolation Skill

短入口优先。只有需要少见参数、完整方法差异或报错历史时，才读 `references/FULL.md`。

默认先读 CSV 前 1-3 行确认列名；直接写插值 JSON job；工具调用保持 `compact=true, debug=false`；失败后才读 `references/FULL.md` 或开 debug；最终只报输出路径。

## 适用任务

- 单字段插值：`mode: single` + `value_column`。
- 指定多字段插值：`mode: custom` + `value_columns`。
- 全数值字段插值：`mode: all`。
- 原始点 CSV 生成网格 CSV，后续可交给 `Filtering-skills` 或 `Plot_pipline`。

## 前置条件

- `task` 固定为 `interpolate_grid`。
- 输入 CSV 必须有坐标列；常见为 `x/y` 或 `X/Y`。
- 输出必须是 CSV；相对路径从 `modules/aeromagnetic` 目录解析。
- `kriging` 依赖 `pykrige`；本机 Miniconda 已装。

## 调用 tools

从 `modules/aeromagnetic` 目录运行：

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/interpolation/run_from_json.py --job <job.json>
```

DeerFlow 中优先创建 job 后调用 `aeromagnetic_interpolate`。

## 模板 JSON 使用方式

| 需求判断 | 模板 |
| --- | --- |
| 单字段插值 | `modules/aeromagnetic/tools/interpolation/examples/interpolate-hc-single.json` |
| 全数值字段插值 | `modules/aeromagnetic/tools/interpolation/examples/interpolate-hc-all.json` |

最小单字段 job：

```json
{
  "task": "interpolate_grid",
  "mode": "single",
  "input_csv": "Input/hc.csv",
  "output_csv": "Output/aeromagnetic_tools/interpolation/hc_plot_value_grid.csv",
  "columns": {"x": "x", "y": "y"},
  "value_column": "plot_value",
  "method": "cubic",
  "parameters": {"grid_points_x": 60, "grid_points_y": 60}
}
```

常用 IDW 变体：

```json
{
  "task": "interpolate_grid",
  "mode": "single",
  "input_csv": "/home/djk/桌面/AgentA/Indata /MagDC_提取_X_Y_MagDC.csv",
  "output_csv": "Output/deerflow_test/magdc_grid_idw.csv",
  "columns": {"x": "X", "y": "Y"},
  "value_column": "MagDC",
  "method": "idw",
  "parameters": {"grid_points_x": 180, "grid_points_y": 180}
}
```

## 参数来源

- `input_csv`、`columns.x/y`、`value_column(s)` 来自用户数据和表头。
- `method` 默认沿用模板；用户要求“反距离”时用 `idw`。
- `idw` 常见参数：`power`、`neighbors`；`kriging` 常见参数：`variogram_model`；`spl` 平滑参数：`smoothing_factor`。

## 跳过条件

- 已有规则网格 CSV 且用户只要等值线图时，直接转 `Plot_pipline`。
- 用户只要滤波且数据已经是网格/序列时，转 `Filtering-skills`。
- 坐标列或值列不明确时，先汇报可用列。

## 人工确认点

- 多个航磁值列同时存在时，让用户选择目标列。
- 网格分辨率会影响速度和图像细节；大数据先用预览分辨率。

## 失败处理

- 缺列：重新读表头，修正 `columns` 或 `value_column(s)`。
- 方法依赖缺失：确认 `/home/djk/miniconda3/bin/python` 环境。
- 相对路径找不到：确认 cwd 是 `modules/aeromagnetic`。

## 输出格式

返回时只报告：

- `task`
- `status`
- `output_csv`
- `method`
- `interpolated_columns`
- 网格尺寸或错误摘要

## 测试样例

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/interpolation/run_from_json.py --job tools/interpolation/examples/interpolate-hc-single.json
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/interpolation/run_from_json.py --job tools/interpolation/examples/interpolate-hc-all.json
```

## 不应该包含

- 数据库操作细节。
- 页面渲染逻辑。
