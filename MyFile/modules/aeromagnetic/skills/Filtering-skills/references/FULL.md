---
name: Filtering-skills
version: v0.1.0
description: 判断并编排航磁清洗、平滑和频率滤波任务，统一调用 JSON 驱动的 filtering tool。
---

# Filtering Skill

## 适用任务

- 单列异常值处理：median、hampel、value_range。
- 多列异常值处理：同一套 1D 方法可对多个数值列逐列处理。
- 全数值列异常值处理：`input.value_columns: "all_numeric"`。
- 网格平滑：gaussian_grid、median_grid。
- 频率滤波：butterworth。
- 多步骤滤波链。

不处理图件渲染、独立插值、数据库和页面交互。

## 前置条件

- 已有 JSON filter job，或用户提供输入 CSV、输出 CSV、值字段和滤波步骤。
- 输入文件只读。
- `input.data_kind` 可选，默认 `series`；`grid` 仅用于 x/y/value 网格数据。
- `input.value_column`、`input.value_columns` 二选一；旧单列写法继续兼容。
- 每个 step 必须包含 `category`、`method` 和可选 `options`。

## 调用 tools

主入口：

```powershell
python tools/filtering/run_from_json.py --job <job.json>
```

从 `/home/djk/桌面/Agent/deer-flow-agent/modules` 目录运行示例 job；推荐解释器为 `/home/djk/miniconda3/bin/python`，并设置 `PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent`。

示例：

```powershell
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/filtering/run_from_json.py --job aeromagnetic/tools/filtering/examples/filter-series-median.json
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/filtering/run_from_json.py --job aeromagnetic/tools/filtering/examples/filter-grid-gaussian.json
```

## 模板 JSON 使用方式

优先使用模块内可直接运行的模板：

| 需求判断 | category/method | 当前模板 |
|---|---|---|
| 一维序列中值滤波 | `cleaning/median` | `modules/aeromagnetic/tools/filtering/examples/filter-series-median.json` |
| 二维网格高斯平滑滤波 | `smoothing/gaussian_grid` | `modules/aeromagnetic/tools/filtering/examples/filter-grid-gaussian.json` |

使用规则：

1. 先根据用户意图选择清理、平滑或频率滤波；当前可复用模板从 `modules/aeromagnetic/tools/filtering/examples/` 中选择。
2. `mode: single` 时用 `input.value_column`；`mode: custom` 时用 `input.value_columns` 列表；`mode: all` 时用 `input.value_columns: "all_numeric"`。
3. `input.data_kind: series` 已验证可配 `median`、`hampel`、`wavelet_denoise`、`savgol`、`butterworth`、`value_range`。
4. `input.data_kind: grid` 已验证可配 `gaussian_grid`、`median_grid`，并且输入要有坐标列映射。
5. 每个 `steps[]` 只描述 `category`、`method`、`options`，不在 skill 中解释算法实现。
6. 输出路径写到 `Output/`，不得写回 `Input/`。
7. 需要视觉判断滤波效果时，滤波完成后再把输出 CSV 交给 plotting skill 绘制对比图。
8. 运行入口统一为 `/home/djk/miniconda3/bin/python tools/filtering/run_from_json.py --job <job.json>`。

## 参数来源

优先级：

1. 用户指定的滤波方法、参数和输出路径。
2. JSON job。
3. `modules/aeromagnetic/knowledge/parameters.yaml`。
4. tool/operator 默认值。

## 跳过条件

- 用户只要求绘图或插值时，跳过本 skill。
- 用户要求“保持原始数据不处理”时，跳过滤波并返回输入路径。
- 缺少滤波步骤时，不猜测方法，要求用户补充。

## 人工确认点

- 覆盖已有输出文件前需要确认。
- 参数可能明显改变异常形态时，建议用户确认并保留原始输出对照。
- 删除、改写原始 Input 文件一律不默认执行。

## 失败处理

- 不支持的滤波方法：返回 `FILTER_UNSUPPORTED` 或异常摘要。
- 缺字段：返回字段名和输入文件。
- 参数越界：停止当前 step，不执行下游 step。
- 输出失败：报告输出路径和异常摘要。

## 输出格式

tool 返回 JSON summary，至少包含：

- `status`
- `tool`
- `tool_version`
- `task`
- `input`
- `output`
- `row_count`
- `steps`
- `provenance`
- `error_code`

## 测试样例

```powershell
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/filtering/run_from_json.py --job aeromagnetic/tools/filtering/examples/filter-series-median.json
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/filtering/run_from_json.py --job aeromagnetic/tools/filtering/examples/filter-grid-gaussian.json
```

## 不应该包含

- 底层滤波算法实现。
- 数据库操作细节。
- 页面渲染逻辑。
- 大段不可测试自然语言。
