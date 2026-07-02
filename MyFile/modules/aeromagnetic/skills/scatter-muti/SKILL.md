---
name: scatter-muti
description: 判断并编排多文件、多批次、多架次航磁散点/轨迹叠加绘图，统一调用 plotting tool 的 plot_multi_batch_scatter task。
---

# scatter-muti Skill

短入口优先。只有多批次样式、字段推断或失败细节不够时，才读 `references/FULL.md`。

默认先抽查每类 CSV/TXT 前 1-3 行确认列名；直接写多批次 JSON job；工具调用保持 `compact=true, debug=false`；失败后才读 `references/FULL.md` 或开 debug；最终只报输出路径。

## 适用任务

- 多文件、多批次、多架次点位叠加。
- 一个目录内按 `glob` 读取 CSV/TXT 并生成总览 PNG/HTML/summary JSON。
- 单文件散点图不走这里，转 `Plot_pipline` 的 `plot_scatter_values`。

## 前置条件

- JSON job 中 `task` 为 `plot_multi_batch_scatter`。
- `inputs.data_dir` 指向目录，`inputs.glob` 选择文件。
- 默认坐标字段用 `X/Y`；用户明确要求经纬度时再用 `Longitude/Latitude`。

## 调用 tools

从 `modules/aeromagnetic` 目录运行：

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job <job.json>
```

DeerFlow 中优先创建 job 后调用 `aeromagnetic_plot`。

## 模板 JSON 使用方式

| 需求判断 | 模板 |
| --- | --- |
| 多批次预览 | `modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-preview.json` |
| 多批次完整版 | `modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-full.json` |
| 运行入口 | `modules/aeromagnetic/tools/plotting/run_from_json.py` |

最小 job：

```json
{
  "task": "plot_multi_batch_scatter",
  "inputs": {"data_dir": "Input/多架次飞行数据", "glob": "*.txt", "recursive": false},
  "outputs": {
    "png": "Output/aeromagnetic_tools/plotting/multi_batch_preview.png",
    "html": "Output/aeromagnetic_tools/plotting/multi_batch_preview.html",
    "summary_json": "Output/aeromagnetic_tools/plotting/multi_batch_preview.summary.json"
  },
  "options": {
    "coordinate_mode": "projected",
    "x_col": "X",
    "y_col": "Y",
    "label_from": "stem",
    "point_size": 3.0,
    "alpha": 0.65,
    "max_points_per_batch": 3000,
    "image_formats": ["png"],
    "dpi": 120
  }
}
```

## 参数来源

- 目录、文件模式、是否递归来自用户输入。
- 坐标列来自表头；默认 `X/Y`。
- `label_from` 常用 `stem`，用文件名区分批次。

## 跳过条件

- 单文件散点、原始样点、轨迹图：转 `Plot_pipline`。
- 需要插值/等值线：转 `interpolation-json` + `Plot_pipline`。

## 人工确认点

- 文件很多或点数很大时，先做 preview，限制 `max_points_per_batch`。
- 用户要求经纬度时，同步调整 `coordinate_mode`、坐标字段和轴标题。

## 失败处理

- 目录为空：检查 `data_dir`、`glob`、`recursive`。
- 缺坐标列：抽查文件表头，修正 `x_col/y_col`。
- 完整失败上下文读 `references/FULL.md`。

## 输出格式

返回时只报告：

- `task`
- `outputs.png`
- `outputs.html`
- `outputs.summary_json`
- 批次数、采样点数或错误摘要

## 测试样例

```bash
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job tools/plotting/examples/plot-multi-batch-preview.json
PYTHONPATH=/home/djk/桌面/AgentA/deerflow/MyFile /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job tools/plotting/examples/plot-multi-batch-full.json
/home/djk/miniconda3/bin/python -m pytest modules/aeromagnetic/tests/tool/test_plotting_script.py -q
```

## 不应该包含

- 数据库操作细节。
- 页面渲染逻辑。
