---
name: Plot_pipline
version: v0.1.0
description: 判断并编排航磁绘图、数据提取和成图前置任务，统一调用 JSON 驱动的 plotting tool。
---

# Plot_pipline Skill

## 适用任务

- 原始表字段提取：`data_extract`。
- 原始表到等值线一条龙：`generate_contour_outputs_from_raw_table_job`。
- 网格 CSV 等值线图：`plot_contour_map`。
- 三列 CSV 散点图：`plot_scatter_values`。
- 标准化表点位/轨迹图：`plot_track_scatter`。
- 标准化表分级样点图：`plot_original_sample_scatter`。
- 折线/曲线图：`plot_line`。

不处理滤波算法选择，不处理独立插值批处理，不处理数据库和页面渲染。

## 前置条件

- 已有 JSON job，或用户提供输入文件、输出目录、任务类型和必要字段映射。
- 原始输入文件只读。
- 对等值线绘图，`grid_csv` 必须包含可解析的 `x/y/value` 字段。
- 对原始表提取，必须能确定 `x`、`y`、`value` 字段。

## 调用 tools

主入口：

```powershell
python tools/plotting/run_from_json.py --job <job.json>
```

从 `/home/djk/桌面/Agent/deer-flow-agent/modules` 目录运行示例 job；测试导入 `modules.aeromagnetic` 时，设置 `PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent`。

示例：

```powershell
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/plotting/run_from_json.py --job aeromagnetic/tools/plotting/examples/plot-contour-preview.json
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/plotting/run_from_json.py --job aeromagnetic/tools/plotting/examples/data-extract-preview.json
```

## 模板 JSON 使用方式

优先使用模块内可直接运行的模板：

| 需求判断 | task | 当前模板 |
|---|---|---|
| 原始表只提取坐标和值字段 | `data_extract` | `modules/aeromagnetic/tools/plotting/examples/data-extract-preview.json` |
| 已有 `grid_csv`，直接画等值线 | `plot_contour_map` | `modules/aeromagnetic/tools/plotting/examples/plot-contour-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-contour-full.json` |
| 三列 CSV 画数值散点图 | `plot_scatter_values` | `modules/aeromagnetic/tools/plotting/examples/plot-scatter-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-scatter-full.json` |
| CSV 中一个数值字段画曲线图 | `plot_line` | `modules/aeromagnetic/tools/plotting/examples/plot-line-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-line-full.json` |
| 标准化表点位/轨迹图 | `plot_track_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-track-scatter-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-track-scatter-full.json` |
| 标准化表分级样点图 | `plot_original_sample_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-original-sample-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-original-sample-full.json` |
| 目录下多文件/批次叠加散点图 | `plot_multi_batch_scatter` | `modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-preview.json`、`modules/aeromagnetic/tools/plotting/examples/plot-multi-batch-full.json` |

使用规则：

1. 先按用户意图只选一个最接近的模板，不要一次混读多个模板。
2. 常用绘图只保留预览版和完整版：`*-preview.json` 用于快速检查字段、范围和样式；`*-full.json` 用于正式交付图件。
3. 预览版默认只输出 PNG、低 DPI、少量整饰；完整版默认输出 PNG/SVG/PDF、高 DPI，并开启图廓、坐标网、比例尺、指北针或正式线面样式。
4. 用户说“预览、先看一下、快速出图、草图”时选预览版；用户说“正式、完整版、报告、交付、出版、高清、多格式”时选完整版。用户未说明时先用预览版。
5. 复制模板到项目 job 目录或新建 job 文件，再替换 `inputs`、`outputs` 和 `options` 中的路径、字段名、标题和样式参数。
6. 有 `grid_csv` 时优先走 `plot_contour_map`，不要额外增加提取或插值步骤。
7. 原始表需要先提取字段时走 `data_extract`；需要原始表到等值线一条龙时，先用插值 tool 生成 grid CSV，再用 `plot_contour_map` 模板出图。
8. 如果输入只有离散点表，不能直接当 `grid_csv` 画等值线；先转给插值 skill 生成 grid CSV，或向用户确认是否只画散点/轨迹图。
9. 无法从表头和用户描述确定数据类型、值列含义、是否已插值、是否已滤波或是否可作为等值线网格时，先报告可用列和判断依据，让用户确认后再生成 job。
10. 用户没要求地图组件或高亮线时，按预览版最小配置生成，不带入额外版式元素。
11. 静态图输出只写 `outputs.png` 作为基础路径，多格式输出写 `options.image_formats`，不要写 `outputs.svg/pdf/jpg/jpeg`。
12. 生成绘图 job 时保留模板或 tool 默认色带；除非用户明确指定色带、要求改变配色风格，或用户提供的既有 job 已设置 `options.fill_colormap`/颜色字段，否则不要主动写入或替换 `fill_colormap`。不要仅因字段名是 `Mag0`、`MagDC`、`MagF0`、`MagCompFilter0` 等航磁字段就推断需要特殊色带；若认为非默认色带有专业价值，只能作为可选变体说明，并以默认色带图作为主输出。
13. 多文件/多架次散点图默认与轨迹图一致，只绘制点，不连线；保持 `connect_points: false`。
14. 多层折线用 `options.y_cols` 或 `options.group_col`，需要交互图时声明 `outputs.html` 或 `options.html.enabled: true`。
15. 比例尺长度、位置、主线粗细、端帽粗细和端帽高度分别用 `map_elements.scale_bar.length/x_fraction/y_fraction/linewidth/tick_linewidth/tick_height_fraction`；比例尺文字字号用 `options.text.scale_bar.fontsize`。
16. 原始样点图可以直接接滤波 tool 的输出 CSV：保持 `x_field/y_field/value_field` 与滤波输出列一致，常见值列为 `plot_value` 或 `MagCompFilter0`。
17. 等值线图可以直接接插值 tool 的输出 grid CSV：保持 `x_col/y_col/value_col` 与插值输出列一致；若插值来自滤波输出，优先用滤波后的值列。
18. job 生成后用 `/home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job <job.json>` 验证。

## Deep-test 固化规则

这些规则来自航磁绘图 25 项深度测试，所有后续 job/workflow 必须遵守：

1. `outputs.png` 是静态图基础路径硬契约；多格式输出必须通过 `options.image_formats` 声明，例如 `["png", "svg"]`。不要在 `outputs` 中声明 `svg`、`pdf`、`jpg`、`jpeg` 或 `image_formats`。
2. tool summary 里的 `plot.metadata.image_paths` 必须报告实际生成的图片路径；不要依赖 `Output/pipeline_scatter` 或其他默认目录作为最终交付路径。
3. `plot_original_sample_scatter` 和 `plot_track_scatter` 均使用 `inputs.path`、`outputs.*`、`options.x_field/y_field/value_field`。不要把它们改写成 `data_extract` 的 `options.x/y/value` 结构。
4. 样式参数必须可验证。`fill_colormap=magnetic_diverging`、`fill_colors`、`fill_level_count` 等参数执行后必须出现在 summary metadata 中；如果不支持某个色带或颜色，必须失败并说明，不允许静默回退到 `viridis`。
5. 第 4 条只约束“用户已指定样式时必须真实生效”，不表示 agent 可以主动选择非默认色带；未指定配色时仍遵守模板默认色带优先。
6. 对 `preprocessing_data.csv` 一类没有 `plot_value` 的处理后表，不要强制使用 `plot_value`。先根据表头选择实际值列，常见候选为 `Mag0`、`MagF0`、`MagComp0`、`MagCompFilter0`；如果任务意图不明确，报告可选列而不是猜测。
7. 中文标题、中文路径或 UTF-8 job 必须用 UTF-8 JSON 写入，运行后以 summary JSON 和文件存在性作为验证依据；PowerShell 控制台显示乱码不能单独判为绘图失败。

## 参数来源

优先级：

1. 用户明确指定的字段、输出路径和绘图参数。
2. JSON job 中已有配置。
3. `modules/aeromagnetic/knowledge/parameters.yaml`。
4. tool/operator 默认值。

## 跳过条件

- 用户只要求滤波或插值，不要求图件输出时，跳过本 skill。
- 已有合格图件且用户只要求复用结果时，跳过运行，返回已有输出路径。
- 无法判断输入是 raw table 还是 grid CSV 时，暂停并要求补充任务类型或字段映射。
- 用户要求等值线但输入看起来是点表、抽取表或标准三列表时，暂停并确认是否先插值；不要把点表路径强行填入 `inputs.grid_csv`。
- 同时存在原始表、抽取表、插值网格或历史图件时，暂停并要求用户确认本次要用哪个文件作为输入。

## 人工确认点

- 输出路径会覆盖已有成果时，需要确认。
- 用户要求删除或改写原始输入文件时，拒绝或要求明确确认；默认不执行破坏性操作。
- 图件用于正式报告前，需要人工检查标题、单位、坐标和色标含义。
- 需要使用非默认色带、特殊颜色列表或会改变图件视觉解释的配色方案时，除非用户已经明确要求，否则先确认或作为附加版本输出，不覆盖默认色带主图。
- 无法明确判断输入是原始点表、标准化抽取表、规则网格、插值结果还是滤波结果时，必须先向用户确认数据类型和下一步路线。
- 无法明确判断值列含义时，必须列出可用数值列让用户选择；不要因为存在 `value`、`plot_value`、`MagF0` 或 `MagCompFilter0` 就自行猜测业务含义。
- 用户要求等值线图但只提供点数据时，必须确认是否允许先插值，以及插值方法和预览/正式输出要求。
- 文件名、目录名或历史输出暗示的处理阶段只能作为线索，不能作为最终判断；最终以用户确认、job provenance 或明确字段映射为准。

## 失败处理

- 缺字段：返回缺失字段名和标准化后的可用列名；agent 应优先用可用列名修正 job 后重试，不要继续沿用错误字段。
- 输入文件不存在：停止执行，返回路径。
- 空输出或无有效数值：停止下游绘图，报告数据问题。
- 绘图库或字体异常：返回 traceback 摘要和 job 路径，不修改输入数据。

## 输出格式

tool 返回 JSON summary，至少包含：

- `status`
- `tool`
- `tool_version`
- `task`
- `inputs`
- `outputs` 或 `output_dir`
- `data`、`grid`、`plot` 中可用的结果摘要
- `error_code`

## 测试样例

```powershell
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/plotting/run_from_json.py --job aeromagnetic/tools/plotting/examples/data-extract-preview.json
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/plotting/run_from_json.py --job aeromagnetic/tools/plotting/examples/plot-contour-preview.json
PYTHONPATH=/home/djk/桌面/Agent/deer-flow-agent /home/djk/miniconda3/bin/python aeromagnetic/tools/plotting/run_from_json.py --job aeromagnetic/tools/plotting/examples/plot-contour-full.json
```

## 不应该包含

- 底层绘图、插值或色级算法实现。
- 数据库操作细节。
- 页面渲染逻辑。
- 大段不可测试自然语言。
