# Token-Saving Skill Guide

这份文档用于把长 skill、长工具输出、长任务状态压缩成可复用的低 token 结构。核心目标不是少做事，而是让 agent 少读、少贴、少重复。

## 核心原则

1. 元数据负责路由，正文负责执行。
2. `SKILL.md` 只放常用路径和最小可执行 schema。
3. 长说明、历史规则、完整参数表放到 `references/FULL.md`。
4. 默认工具输出用 compact summary。
5. 只有调试、少见任务、schema 不确定时才读完整文档或开启 debug。
6. 对话状态只保存当前任务摘要，不保存完整 JSON 和大 traceback。

## 默认执行策略

适合 CSV -> JSON jobs -> tools -> artifact 的任务：

```text
读 CSV 前 1-3 行确认列名。
直接写 3-4 个 JSON job，不要反复读模板全文。
工具全部 compact=true, debug=false。
只在失败时读原始文档或开 debug。
最终只报输出路径。
```

展开成 agent 行为：

- 先用 `head`、`read_file` 范围读取或 pandas 只读前 1-3 行，确认列名和分隔符。
- 根据短版 `SKILL.md` 直接生成必要 job：预览、插值、滤波、最终图等。
- 调工具时显式保持 `compact: true`、`debug: false`，除非短错误不够定位。
- 失败后先看 compact error；仍不够时才读 `references/FULL.md` 或用 `debug: true` 重跑。
- 给用户的最终回复只放最关键输出路径和必要参数，不贴完整 JSON。

## 推荐目录结构

```text
some-skill/
  SKILL.md
  references/
    FULL.md
```

`SKILL.md` 是短入口。  
`references/FULL.md` 保存旧长文档或完整参数说明。

## SKILL.md 短版写法

短版正文建议控制在 50 到 150 行。保留这些内容：

- 什么时候使用这个 skill
- 必要前置条件
- 调用哪个 tool 或脚本
- 1 到 3 个最小 JSON/job 示例
- 参数从哪里来
- 什么情况跳过或转给其他 skill
- 常见失败怎么处理
- 最终只汇报哪些字段
- 什么时候读取 `references/FULL.md`

不要在短版里放：

- 大量历史解释
- 完整 traceback 示例
- 所有参数枚举
- 多套重复模板
- 不常用方法细节
- 和当前 skill 无关的泛化说明

## 短版模板

```markdown
---
name: your-skill-name
description: 一句话说明用途，并写清楚触发场景。
---

# Your Skill

短入口优先。只有复杂参数、少见任务、schema 不确定或报错定位时，才读 `references/FULL.md`。

## 适用任务

- 常用任务 A。
- 常用任务 B。
- 常用任务 C。

## 前置条件

- 输入文件必须存在。
- 先检查表头/字段/路径。
- 相对路径从指定工作目录解析。

## 调用 tools

```bash
python tools/xxx/run_from_json.py --job <job.json>
```

在平台中优先创建 job 后调用注册工具。

## 模板 JSON 使用方式

| 需求判断 | 模板 |
| --- | --- |
| 快速预览 | `tools/xxx/examples/preview.json` |
| 最终输出 | `tools/xxx/examples/full.json` |

最小 job：

```json
{
  "task": "task_name",
  "inputs": {"path": "Input/example.csv"},
  "outputs": {"png": "Output/example.png"},
  "options": {"x_col": "X", "y_col": "Y", "value_col": "Value"}
}
```

## 参数来源

- 路径来自用户输入。
- 字段来自表头。
- 未指定参数用模板默认值，并说明。

## 跳过条件

- 如果用户要做另一类任务，转给对应 skill。
- 如果关键字段不明确，先列出可用字段让用户选择。

## 人工确认点

- 多个候选值列同时存在时，让用户选择。
- 会明显影响结果的参数需要说明。

## 失败处理

- 缺列：重新读表头。
- 路径错误：确认 cwd 和相对路径。
- 仍不够：读取 `references/FULL.md`。

## 输出格式

只汇报：

- `status`
- `task`
- 输入路径
- 输出路径
- 关键参数
- 错误摘要

## 测试样例

```bash
python tools/xxx/run_from_json.py --job tools/xxx/examples/preview.json
```
```

## FULL.md 归档规则

把旧长文档原样保存到：

```text
references/FULL.md
```

短版 `SKILL.md` 只引用它：

```markdown
复杂参数、少见方法或失败定位时，读取 `references/FULL.md`。
```

不要在短版里复制 FULL 的大段内容。

## 工具输出 compact 规则

默认工具返回：

```json
{
  "status": "success",
  "task": "plot_contour_map",
  "input": "Input/example.csv",
  "output": "Output/example.png",
  "rows": 10000,
  "method": "idw",
  "dpi": 300
}
```

失败默认返回：

```json
{
  "status": "failed",
  "error": "Missing column X",
  "available_columns": ["X", "Y", "MagDC"]
}
```

完整日志只在显式开启时返回：

```json
{
  "debug": true
}
```

## 对话状态压缩

长任务中，每轮只保留任务状态摘要：

```text
当前任务：
- 输入：/path/to/input.csv
- 列：X, Y, MagDC
- 流程：IDW 插值 -> gaussian_grid -> contour
- 参数：180x180, sigma=1.0, 15 levels, 300 dpi
- 最新输出：/path/to/output.png
```

不要反复保存：

- 完整 CSV
- 完整 job JSON
- 完整工具 summary
- 完整 traceback
- 无关 skill 描述

## 平台层建议

- skill 列表只注入 `name`、`description`、`location`。
- 系统提示写成“先用 metadata 路由，只读命中的 skill”。
- 开启工具输出预算保护，把大输出落盘或截断。
- 本地/MCP 工具多时启用工具搜索或延迟 schema 加载。
- read_file 要按需读局部，避免一次读完整长文档。

## 航磁任务最小上下文示例

```text
输入 CSV: /home/djk/桌面/AgentA/Indata /MagDC_提取_X_Y_MagDC.csv
列: X, Y, MagDC
目标: 平滑等值线图
流程:
1. IDW 插值，180x180
2. gaussian_grid sigma=1.0
3. plot_contour_map，15 级，300 dpi
输出: Output/deerflow_test/magdc_contour.png
```

这类摘要通常足够继续修改参数，例如“改成 20 级”“sigma 调大”“换 kriging”，不需要重新读长文档。

## 航磁默认执行策略

```text
1. 读 CSV 前 1-3 行，确认列名为 X, Y, MagDC。
2. 直接写 3-4 个 job：
   - scatter preview
   - interpolate grid
   - gaussian grid filter
   - contour final
3. 调 `aeromagnetic_*` 工具时用 compact=true, debug=false。
4. 只有失败时读 `skills/*/references/FULL.md` 或 debug=true。
5. 最终只报 PNG/CSV 输出路径，少量说明方法、sigma、DPI、level_count。
```

## 检查清单

- `SKILL.md` 是否小于 150 行。
- 是否有 `references/FULL.md` 保存完整旧内容。
- 短版是否包含最小可执行 job。
- 是否明确何时读取 FULL。
- 是否避免完整 traceback 和大 JSON。
- 工具默认是否 compact。
- 测试是否仍能找到必须保留的模板路径和章节名。
- 真实示例是否跑通。
