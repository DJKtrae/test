---
name: scatter-muti
version: v0.1.0
description: 判断并编排多批次散点/轨迹叠加绘图，统一调用 plotting tool 的 plot_multi_batch_scatter task。
---

# scatter-muti Skill

## 适用任务

- 多文件、多架次、多批次散点叠加。
- 按文件名、父目录或相对路径生成批次标签。
- 输出静态图、交互 HTML 和批次摘要 JSON。

不处理等值线图、滤波、独立插值、数据库和页面渲染。

## 前置条件

- 输入目录存在。
- JSON job 中 `task` 为 `plot_multi_batch_scatter`。
- 能确定坐标字段，默认优先 `X/Y`；用户明确要求经纬度时使用 `Longitude/Latitude`。
- 原始输入文件只读。

## 调用 tools

主入口：

```powershell
python tools/plotting/run_from_json.py --job <job.json>
```

从 `/home/djk/桌面/Agent/deer-flow-agent/modules` 目录运行示例 job；推荐解释器为 `/home/djk/miniconda3/bin/python`，并设置 `PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent`。
从 `plot-skills` 根目录运行时，等价入口是 `modules/aeromagnetic/tools/plotting/run_from_json.py`。

job 必须使用：

```json
{ "task": "plot_multi_batch_scatter" }
```

## 模板 JSON 使用方式

本任务使用 plotting tool，模板库只使用模块内 `modules/aeromagnetic/tools/plotting/examples/`：

| 需求判断 | task | 当前模板 |
|---|---|---|
| 多文件、多批次散点/轨迹叠加预览 | `plot_multi_batch_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-preview.json` |
| 多文件、多批次散点/轨迹叠加完整版 | `plot_multi_batch_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-full.json` |

使用规则：

1. 以 `plot-multi-batch-preview.json` 或 `plot-multi-batch-full.json` 为默认参考，只修改输入、输出和显示参数。
2. 新 job 的运行入口统一使用 `tools/plotting/run_from_json.py`。
3. 替换 `inputs.data_dir`、`inputs.glob`、`inputs.recursive`，输出统一写到 `Output/` 下。
4. 默认坐标字段使用 `X/Y`；用户明确要求经纬度时再改为 `Longitude/Latitude`，并同步 `coordinate_mode`、坐标轴标题。
5. 静态图只声明 `outputs.png`，多格式写 `options.image_formats`，不要声明 `outputs.svg`。
6. 批次数量或点数很大时，先确认 `max_points_per_batch`、HTML 输出和是否下采样。
7. 多文件图默认只绘点、不连线，保持 `connect_points: false`，使其与轨迹散点图表现一致。
8. 运行后检查 PNG、按 `options.image_formats` 派生出的 SVG/PDF/JPG、HTML、summary JSON 是否生成。

## 参数来源

优先级：

1. 用户指定的输入目录、glob、坐标字段和输出路径。
2. JSON job。
3. `modules/aeromagnetic/knowledge/parameters.yaml`。
4. tool/operator 默认值。

## 跳过条件

- 输入目录没有匹配文件时，停止并报告，不创建空图。
- 用户只要求单文件散点图时，转给 `Plot_pipline` skill 的普通散点 task。
- 用户只要求滤波/插值时，跳过本 skill。

## 人工确认点

- HTML 输出可能较大，超大数据量需要确认是否下采样。
- 覆盖已有 PNG、派生静态图、HTML、summary 输出前需要确认。

## 失败处理

- 缺少坐标字段：返回缺字段和候选字段。
- 没有有效坐标行：停止绘图并报告数据质量。
- 输出失败：返回目标路径和异常摘要。

## 输出格式

tool 返回 JSON summary，至少包含：

- `status`
- `task`
- `outputs.png`
- `plot.metadata.image_paths` 中的 `svg` 或其他派生静态格式
- `outputs.html`
- `outputs.summary_json`
- `plot.batch_count`
- `plot.total_rows`
- `error_code`

## 测试样例

当前模板可直接使用真实多架次目录 `Input/多架次飞行数据` 验证；该目录下 `*.txt` 文件默认使用 `X/Y` 坐标列。多文件图应与轨迹散点图表现一致：只绘制点，不连线，差异仅为按批次着色和显示图例。

```powershell
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/plotting/run_from_json.py --job aeromagnetic/tools/plotting/examples/plot-multi-batch-preview.json
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/plotting/run_from_json.py --job aeromagnetic/tools/plotting/examples/plot-multi-batch-full.json
/home/djk/miniconda3/bin/python -m pytest modules/aeromagnetic/tests/tool/test_plotting_script.py -q
```

## 不应该包含

- 底层散点绘图算法实现。
- 数据库操作细节。
- 页面渲染逻辑。
- 大段不可测试自然语言。
