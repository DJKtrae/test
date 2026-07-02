---
name: Filtering-skills
description: 航磁 CSV 序列/网格滤波编排。用于 median、hampel、value_range、wavelet、Savitzky-Golay、Butterworth、gaussian_grid、median_grid 等 JSON 驱动滤波任务。
---

# Filtering Skill

短入口优先。只有遇到少见滤波参数、报错定位或需要完整历史规则时，才读 `references/FULL.md`。

默认先读 CSV 前 1-3 行确认列名；直接写滤波 JSON job；工具调用保持 `compact=true, debug=false`；失败后才读 `references/FULL.md` 或开 debug；最终只报输出路径。

## 适用任务

- 单列序列清洗/平滑：`mode: single` + `input.data_kind: series`。
- 多列或全数值列处理：`mode: custom` 或 `mode: all`。
- 二维网格平滑：`input.data_kind: grid` + `gaussian_grid` 或 `median_grid`。

## 前置条件

- 输入 CSV 必须存在；相对路径从 `modules/aeromagnetic` 目录解析。
- `input.value_column`、`input.value_columns` 二选一；网格数据还要给 `input.columns.x/y`。
- 先看表头再填字段名。不要猜测业务值列。

## 调用 tools

从 `modules/aeromagnetic` 目录运行：

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/filtering/run_from_json.py --job <job.json>
```

DeerFlow 中优先创建 job 后调用 `aeromagnetic_filter`。

## 模板 JSON 使用方式

| 需求判断 | 模板 |
| --- | --- |
| 序列中值滤波 | `modules/aeromagnetic/tools/filtering/examples/filter-series-median.json` |
| 网格高斯平滑 | `modules/aeromagnetic/tools/filtering/examples/filter-grid-gaussian.json` |

最小序列 job：

```json
{
  "mode": "single",
  "input": {"path": "Input/hc.csv", "data_kind": "series", "value_column": "plot_value"},
  "output": {"path": "Output/aeromagnetic_tools/filtering/series_median.csv"},
  "steps": [{"category": "cleaning", "method": "median", "options": {"kernel_size": 3}}]
}
```

最小网格高斯 job：

```json
{
  "mode": "single",
  "input": {
    "path": "Input/hc_grid.csv",
    "data_kind": "grid",
    "columns": {"x": "x", "y": "y"},
    "value_column": "value"
  },
  "output": {"path": "Output/aeromagnetic_tools/filtering/grid_gaussian.csv"},
  "steps": [{"category": "smoothing", "method": "gaussian_grid", "options": {"sigma": 1.0}}]
}
```

## 参数来源

- 文件路径、坐标列、值列来自用户输入或 CSV 表头。
- `sigma`、`kernel_size`、阈值等来自用户要求；用户未指定时使用模板默认值并说明。
- 复杂方法参数见 `references/FULL.md`。

## 跳过条件

- 用户只要求插值时，转 `interpolation-json`。
- 用户只要求出图时，转 `Plot_pipline`。
- 输入列不明确时，先列出可用列而不是运行。

## 人工确认点

- 多个数值列都像航磁值时，让用户选目标列。
- 会改变数据统计特征的强滤波，需要说明方法和参数。

## 失败处理

- 缺列：重新读表头并修正 `value_column`、`value_columns` 或 `columns.x/y`。
- 相对路径找不到：确认 cwd 是 `modules/aeromagnetic`。
- 需要完整 traceback 或旧规则：读取 `references/FULL.md`。

## 输出格式

返回时只报告：

- `task`
- `status`
- 输入路径
- 输出 CSV 路径
- 方法和关键参数
- 错误摘要

## 测试样例

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/filtering/run_from_json.py --job tools/filtering/examples/filter-series-median.json
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/filtering/run_from_json.py --job tools/filtering/examples/filter-grid-gaussian.json
```

## 不应该包含

- 数据库操作细节。
- 页面渲染逻辑。
