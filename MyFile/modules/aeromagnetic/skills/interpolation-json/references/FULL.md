---
name: interpolation-json
version: v0.1.0
description: 判断并编排 CSV 网格插值任务，统一调用 JSON 驱动的 interpolation tool。
---

# Interpolation Skill

## 适用任务

- 单字段插值：`mode=single`。
- 指定多字段插值：`mode=custom`。
- 全部数值字段插值：`mode=all`。
- 坐标字段可以用表头、索引或列号配置。

不处理滤波、图件渲染、数据库和页面交互。

## 前置条件

- JSON job 中 `task` 必须是 `interpolate_grid`。
- 输入 CSV 存在且包含两个坐标字段。
- 至少有一个可插值数值字段。
- 输出路径不能写入 `Input/`。

## 调用 tools

主入口：

```powershell
python tools/interpolation/run_from_json.py --job <job.json>
```

从 `/home/djk/桌面/Agent/deer-flow-agent/modules` 目录运行示例 job；推荐解释器为 `/home/djk/miniconda3/bin/python`，并设置 `PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent`。

示例：

```powershell
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/interpolation/run_from_json.py --job aeromagnetic/tools/interpolation/examples/interpolate-hc-single.json
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/interpolation/run_from_json.py --job aeromagnetic/tools/interpolation/examples/interpolate-hc-all.json
```

## 模板 JSON 使用方式

优先使用模块内可直接运行的模板：

| 需求判断 | mode | 当前模板 |
|---|---|---|
| 只插值一个数值字段 | `single` | `modules/aeromagnetic/tools/interpolation/examples/interpolate-hc-single.json` |
| 插值除坐标外全部数值字段 | `all` | `modules/aeromagnetic/tools/interpolation/examples/interpolate-hc-all.json` |

模块内插值模板的核心字段如下：

- `task` 固定为 `interpolate_grid`。
- `input_csv`、`output_csv` 分别是输入和输出 CSV。
- `columns.x`、`columns.y` 指定坐标列，可用表头、`{"header": "列名"}`、`{"index": 0}` 或 `{"number": 1}`。
- `value_column` 用于 `mode: single`。
- `value_columns` 用于 `mode: custom` 或 `all_numeric`。
- `method` 已验证支持 `cubic`、`idw`、`kriging`、`spl`；`kriging` 依赖 `pykrige`。
- `parameters` 放网格点数、邻域数、幂次等方法参数。

使用规则：

1. 单字段插值选 `interpolate-hc-single.json`，替换 `input_csv`、`output_csv`、`columns`、`value_column` 和 `method`。
2. 全数值字段插值选 `interpolate-hc-all.json`，确认坐标列不会被当作值列。
3. 指定多字段但不是全部字段时，新建 job 使用 `mode: custom` 和 `value_columns`。
4. 裸整数列号默认按 0-based index 理解；用户说“第 1 列”时优先写成 `{"number": 1}` 或显式设置 `column_index_base`。
5. 输出路径不得位于 `Input/`。
6. `idw` 常用 `power`、`neighbors`；`kriging` 常用 `variogram_model`；`spl` 平滑参数名是 `smoothing_factor`。
7. 运行入口统一为 `/home/djk/miniconda3/bin/python tools/interpolation/run_from_json.py --job <job.json>`。

## 参数来源

优先级：

1. 用户指定的坐标字段、值字段、插值方法和网格参数。
2. JSON job。
3. `modules/aeromagnetic/knowledge/parameters.yaml`。
4. tool/operator 默认值。

## 跳过条件

- 用户已有合格 grid CSV 且只要求绘图时，跳过插值，转给绘图 skill。
- 缺少坐标字段或值字段时，停止并要求补充字段映射。
- 用户只要求滤波时，跳过本 skill。

## 人工确认点

- 输出覆盖已有 grid CSV 前需要确认。
- 插值参数影响专业结果时，正式成果前需要人工复核。

## 失败处理

- 缺字段：返回字段配置项和输入表头。
- 无数值行：停止并报告数据质量。
- 不支持的插值方法：返回方法名和支持列表。
- 输出路径在 `Input/` 下：拒绝写入。

## 输出格式

tool 返回 JSON summary，至少包含：

- `status`
- `tool`
- `tool_version`
- `output_csv`
- `method`
- `interpolated_columns`
- `implementation_root`
- `error_code`

## 测试样例

```powershell
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/interpolation/run_from_json.py --job aeromagnetic/tools/interpolation/examples/interpolate-hc-single.json
```

## 不应该包含

- 底层插值算法实现。
- 数据库操作细节。
- 页面渲染逻辑。
- 大段不可测试自然语言。
