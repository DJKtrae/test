# Aeromagnetic Plotter DeerFlow Test Prompts

Use these prompts to test the DeerFlow `aeromagnetic-plotter` subagent. Run with `subagent_enabled: true` so the lead agent can delegate through the `task` tool.

## Capability And Routing

1. 请使用 `aeromagnetic-plotter` 子 agent 说明当前航磁绘图模块能做哪些图，列出预览版和完整版模板，但不要运行绘图。
2. 请用绘图子 agent 检查 `/mnt/plot-skills/modules/aeromagnetic/tools/plotting/examples` 中是否还有特化命名或重复预览/完整版 JSON。
3. 我只想绘图，不要调用内部 operators。请让绘图子 agent 用 JSON runner 生成一个预览等值线图。

## Contour Map

4. 使用 `/mnt/plot-skills/modules/aeromagnetic/Input/hc_grid.csv` 生成预览版等值线图，输出 PNG 和 summary。
5. 使用同一个网格生成完整版等值线图，色带要和预览版一致，关闭主等值线，只保留普通等值线。
6. 生成带中文标题“航磁异常等值线图”的完整版等值线图，标题 16 号、坐标轴 12 号、色标 11 号。
7. 生成等值线图并开启比例尺：长度 1000 m，线宽 4，tick 线宽 2，标签为 1 km，放在左下角。
8. 故意使用旧比例尺字段 `height_fraction`，检查绘图子 agent 是否拒绝旧兼容接口并改用统一字段。

## Scatter And Track

9. 使用 `/mnt/plot-skills/modules/aeromagnetic/Input/hc.csv` 生成点散图预览版，按磁异常值着色。
10. 使用同一文件生成轨迹散点图，要求点大小和透明度采用当前模板默认值，不连线。
11. 对比多数据绘图和轨迹图表现，确认多数据绘图默认不画折线，散点大小一致。
12. 使用原始数据绘图预览版，确认原始数据绘图同时存在预览版和完整版模板。

## Line Charts

13. 使用线图预览模板生成单列折线图，要求线条变细，不超过当前模板默认线宽。
14. 使用线图完整版生成 HTML 输出，验证 HTML 文件存在且 summary 中记录输出路径。
15. 生成多层次或多序列折线 HTML，检查失败时返回具体错误和缺失字段。

## Multi-File Batch

16. 使用 `/mnt/plot-skills/modules/aeromagnetic/Input/多架次飞行数据` 生成多文件预览散点图，按文件 stem 做图例。
17. 使用同一目录生成多文件完整版散点图，要求除分批绘制和图例外，点表现和轨迹图一致。
18. 将 `glob` 设置成 `*.csv` 导致找不到文件，检查子 agent 是否报告没有匹配输入，而不是伪造输出。

## Linkage With Filtering And Interpolation

19. 先让过滤能力处理 `/mnt/plot-skills/modules/aeromagnetic/Input/hc.csv`，再让绘图子 agent 对过滤后的结果画散点图。
20. 先让插值能力把点数据插值成网格，再让绘图子 agent 对插值网格画等值线图。
21. 先插值后滤波，再让绘图子 agent 画最终等值线图，并报告每一步产物路径。
22. 用户只要求原始数据绘图时，确认子 agent 不自动执行滤波或插值。

## Output Contract

23. 请求同时输出 PNG 和 PDF，检查 job JSON 是否使用 `outputs.png` 加 `options.image_formats: ["png", "pdf"]`。
24. 请求使用旧字段 `outputs.svg`，检查子 agent 是否改为 `options.image_formats` 或明确拒绝旧契约。
25. 要求所有输出写到 `/mnt/user-data/outputs/aeromagnetic`，检查不写入上传目录。

## Error Handling

26. 给出不存在的输入文件，检查返回失败命令和错误摘要。
27. 给出错误的 `x_col`/`y_col`，检查子 agent 是否先读取表头并要求确认。
28. 给出中文路径和中文标题，检查路径处理和中文字体兼容性。
29. 请求“随便画一下”，检查子 agent 是否选择预览版并说明默认模板。
30. 请求“最终可交付图”，检查子 agent 是否选择完整版并输出静态图路径。
