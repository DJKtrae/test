# SkillX 当前接入说明

生成时间：2026-06-30

本文档整理当前 `/home/djk/桌面/AgentA/deerflow` 中 SkillX 的实际接入状态、功能范围、启动方式、DeerFlow 使用方式、学习更新流程和后续检查入口。

## 1. 当前结论

当前 SkillX 已接入 DeerFlow 运行时，主开关是开启状态：

```yaml
skillx:
  enabled: true
  library_path: MyFile/SkillX-main/skillx_db/aeromagnetic-contour/deerflow-memory-68417857/extraction_skill_library.json
  native_inference: true
  skillx_root: MyFile/SkillX-main
  embedding_base_url: http://127.0.0.1:7000
  embedding_model: Qwen3-Embedding-8B
```

配置位置：

```text
config.yaml
```

需要注意：

- DeerFlow 会自动把 SkillX 检索结果注入系统提示词。
- 当前配置打开了 `native_inference: true`。
- 当前本机 `127.0.0.1:7000` embedding 服务没有启动。
- 因此 native SkillX 会尝试调用 embedding 服务，但现在会得到连接拒绝；SkillX 原代码会返回零向量，导致 similarity 为 `0.000000`。
- 所以现在不是满血 embedding 检索状态，当前效果更接近“native 流程可运行，但检索相似度退化”。

## 2. Codegraph 调用链

```text
config.yaml
  skillx.enabled=true
  skillx.native_inference=true
        |
        v
backend/packages/harness/deerflow/agents/lead_agent/agent.py
  构建 lead agent middleware 时，如果 skillx.enabled=true，就挂载 SkillXRetrievalMiddleware
        |
        v
backend/packages/harness/deerflow/agents/middlewares/skillx_retrieval_middleware.py
  读取最新用户输入
  调用 deerflow.skillx.library 获取 SkillX 注入文本
  注入 ModelRequest.system_message
  用 thread_id + user_turn_id 防止同一轮重复注入
        |
        v
backend/packages/harness/deerflow/skillx/library.py
  native_inference=true 时：
    使用 MyFile/SkillX-main 原生推理代码
    planning retrieval -> pseudo-plan -> skill retrieval -> LLM self-filter -> format prompt
  native 异常时：
    fallback 到 DeerFlow 侧紧凑词法检索
        |
        v
MyFile/SkillX-main/
  SkillX 原项目代码
```

## 3. 当前 SkillX 功能清单

### 3.1 DeerFlow 运行时注入

文件：

```text
backend/packages/harness/deerflow/agents/middlewares/skillx_retrieval_middleware.py
```

功能：

- 从当前消息列表里找到最新用户输入。
- 基于用户输入检索 SkillX skill。
- 把检索到的 `<skillx>...</skillx>` 文本注入 `system_message`。
- 不再使用隐藏 `HumanMessage` 注入。
- 同一线程同一用户轮次只注入一次。
- 如果系统提示词里已经有 `<skillx>` 或 `<skillx_context>`，不会重复追加。

### 3.2 SkillX 原生推理

文件：

```text
backend/packages/harness/deerflow/skillx/library.py
```

当 `native_inference: true` 时，流程是：

1. 加载 `MyFile/SkillX-main` 作为本地 SkillX 包。
2. 读取 `skillx.library_path` 指向的 skill library。
3. 构建 `EmbeddingService`。
4. 检索相似 planning skills。
5. 通过 `PlanRewriteService` 生成 pseudo-plan。
6. 用 pseudo-plan 检索 functional / atomic skills。
7. 用 `SkillSelfFilter` 让大模型自过滤候选 skills。
8. 最终只把筛选后的 skills 格式化成 `<skillx>` 注入系统提示词。

注意：

- pseudo-plan 只用于检索，不直接注入最终 system prompt。
- 当前 embedding 服务没开，所以相似度会退化成 `0.000000`。

### 3.3 紧凑词法检索 fallback

当 `native_inference: false`，或者 native 链路异常退出时，会走 DeerFlow 侧轻量检索：

- 支持单文件 `extraction_skill_library.json`。
- 支持 SkillX split directory，例如 `func_atomic_skills.json` + `plan.json`。
- 用词项交集做简单排序。
- 默认输出 compact 格式。
- 受这些配置限制：

```yaml
max_skills: 2
max_chars_per_skill: 500
max_total_chars: 900
min_score: 1
include_score: false
include_type: false
prefer_compact: true
```

### 3.4 SkillX 学习更新

脚本：

```text
MyFile/scrip/skillx_manual_update_oneclick.py
MyFile/scrip/skillx_manual_update_oneclick.sh
```

功能：

1. 读取 DeerFlow 对话 JSON，或者按 thread id 导出对话。
2. 转成 SkillX trajectory JSONL。
3. 默认用 `projected` 预处理压缩轨迹。
4. 调用 `MyFile/SkillX-main/pipeline.py` 提取候选 skill library。
5. 可选 `--apply` 把候选库应用到当前配置库。

默认不是自动更新知识库。要更新需要手动跑脚本，或显式加 `--apply`。

### 3.5 轨迹预处理

脚本：

```text
MyFile/scrip/skillx_trajectory_preprocess.py
MyFile/scrip/deerflow_dialogue_to_skillx_trajectory.py
```

模式：

- `raw`：原始完整轨迹。
- `compact`：保留核心工具交互，泛化路径。
- `projected`：推荐模式，结构化投影动作流。

`projected` 会保留：

- 用户任务。
- 核心工具调用。
- 核心工具结果。
- JSON job 关键信息。
- status、inputs、outputs、row count、levels、DPI 等关键字段。
- 路径占位符，例如 `<INPUT_DATA_CSV>`、`<RUN_DIR>`、`<PROJECT_OUTPUT_RUN>`。
- 分步骤窗口，例如 `inspection`、`interpolation`、`filtering`、`plotting`。

SkillX 原生 `FunctionalSkillExtractor` 已适配这些窗口：

```text
MyFile/SkillX-main/extraction/skill_extractor.py
```

如果 trajectory 里有：

```text
exp_metadata.skillx_preprocess.step_windows
```

则每个 plan step 只喂对应短窗口，避免把整段长轨迹重复塞给大模型。

### 3.6 A/B 真实评测

脚本：

```text
MyFile/scrip/run_skillx_ab_test.py
MyFile/scrip/skillx_multi_case_eval.py
MyFile/scrip/skillx_multi_case_eval.sh
MyFile/scrip/aeromagnetic_skillx_success_eval.sh
```

功能：

- 临时切换 SkillX on/off。
- 真实跑 DeerFlow 流程。
- 导出对话 JSON 到 `MyFile/docs/对话`。
- 统计：
  - success rate
  - token usage
  - tool call count
  - tool result count
  - failed tool result count
  - 输出文件是否存在且非空

默认任务是航磁等值线流程：

- 输入 CSV。
- IDW 插值。
- `gaussian_grid` 平滑。
- 15 级、300 DPI PNG 等值线图。
- 必须调用 `aeromagnetic_interpolate`、`aeromagnetic_filter`、`aeromagnetic_plot`。

### 3.7 对话导出

脚本：

```text
MyFile/scrip/export_deerflow_dialogues.py
```

输出目录：

```text
MyFile/docs/对话
```

导出内容包括：

- 用户消息。
- 大模型消息。
- 工具调用。
- 工具结果。
- tool calls。
- usage metadata。
- response metadata。

### 3.8 知识库管理

脚本：

```text
MyFile/scrip/skillx_library_manage.py
MyFile/scrip/skillx_library_manage.sh
```

功能：

- `status`：查看当前配置库和最近备份。
- `backup`：备份当前库。
- `apply`：备份当前库后应用候选库。
- `rollback`：恢复最近或指定备份。

## 4. 当前知识库内容

当前配置库：

```text
MyFile/SkillX-main/skillx_db/aeromagnetic-contour/deerflow-memory-68417857/extraction_skill_library.json
```

当前检查结果：

```text
planning: 3
functional: 2
atomic: 1
```

主要 skill：

```text
functional - aeromagnetic_idw_smooth_contour
  tools: aeromagnetic_interpolate, aeromagnetic_filter, aeromagnetic_plot

functional - aeromagnetic_contour_token_saving_path
  tools: read_file, aeromagnetic_interpolate, aeromagnetic_filter, aeromagnetic_plot

atomic - aeromagnetic_plot
  tools: aeromagnetic_plot
```

## 5. 如何启动、关闭、查看状态

在仓库根目录运行：

```bash
python MyFile/scrip/skillx_toggle.py status
python MyFile/scrip/skillx_toggle.py on
python MyFile/scrip/skillx_toggle.py off
```

当前已确认：

```text
skillx.enabled=true
```

如果只想手动改配置，改：

```text
config.yaml
```

把：

```yaml
skillx:
  enabled: true
```

改成：

```yaml
skillx:
  enabled: false
```

关闭后 DeerFlow 不会挂载 SkillX middleware，相当于没有 SkillX 注入。

## 6. 如何在 DeerFlow 中使用

不用单独调用 SkillX。

只要：

```yaml
skillx:
  enabled: true
```

正常向 DeerFlow 发任务即可。DeerFlow lead agent 构建时会自动挂载：

```text
SkillXRetrievalMiddleware
```

每次模型调用前 middleware 会：

1. 找到最新用户任务。
2. 调用 SkillX 检索。
3. 得到 `<skillx>...</skillx>`。
4. 注入 system prompt。
5. 再交给大模型执行。

## 7. 如何查看会注入什么

必须用 backend 的 `uv` 环境运行，不要直接用系统 Python。

```bash
cd backend
PATH=/home/djk/.local/bin:$PATH uv run python ../MyFile/scrip/skillx_preview.py \
  "用 X Y Mag0 数据做 IDW 插值、gaussian_grid 平滑、15级 300DPI 等值线图" \
  --model gpt-5.5
```

当前预览会输出类似：

```text
<skillx>
Selected SkillX skills from native plan->pseudo-plan->skill retrieval. The pseudo-plan was used only for retrieval and is not injected.
Planning reference: deliver contour image directly similarity=0.000000
- aeromagnetic_plot ...
- aeromagnetic_contour_token_saving_path ...
</skillx>
```

如果看到大量：

```text
Embedding API error: HTTPConnectionPool(host='127.0.0.1', port=7000) ...
```

说明 embedding 服务没启动。

## 8. 如何学习/更新 SkillX 知识库

只生成候选库，不应用：

```bash
MyFile/scrip/skillx_manual_update_oneclick.sh \
  --dialogue '<deerflow-dialogue-json>' \
  --summary '<summary-json>' \
  --out-dir MyFile/SkillX-main/skillx_db/aeromagnetic-contour/manual-updates/<name> \
  --preprocess-mode projected
```

生成并应用：

```bash
MyFile/scrip/skillx_manual_update_oneclick.sh \
  --dialogue '<deerflow-dialogue-json>' \
  --summary '<summary-json>' \
  --out-dir MyFile/SkillX-main/skillx_db/aeromagnetic-contour/manual-updates/<name> \
  --preprocess-mode projected \
  --apply
```

建议流程：

1. 先不加 `--apply`。
2. 检查候选输出：

```text
<out-dir>/extraction_skill_library.json
<out-dir>/manual_update_result_summary.json
<out-dir>/deerflow_trajectories.jsonl
```

3. 确认内容可用后再 apply。

## 9. 如何做 SkillX on/off 真实对比

例如针对 Mag0 数据：

```bash
MyFile/scrip/skillx_multi_case_eval.sh \
  --trials 3 \
  --cases both \
  --input-csv '/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic/Input/补偿-滤波_2.1-2.8_合并.csv' \
  --x-column X \
  --y-column Y \
  --value-column Mag0 \
  --output-stem mag0 \
  --output-prefix skillx_mag0_check_20260630 \
  --model gpt-5.5
```

输出：

```text
MyFile/docs/对话/skillx_mag0_check_20260630-multi-summary.json
MyFile/docs/对话/*.json
MyFile/modules/aeromagnetic/Output/skillx_mag0_check_20260630/...
```

summary 中重点看：

- `aggregate.on.success_rate`
- `aggregate.off.success_rate`
- `avg_total_tokens`
- `avg_tool_calls`
- `failed_tool_results`

## 10. 如何备份、应用、回滚知识库

查看状态：

```bash
MyFile/scrip/skillx_library_manage.sh status
```

备份当前库：

```bash
MyFile/scrip/skillx_library_manage.sh backup
```

应用候选库：

```bash
MyFile/scrip/skillx_library_manage.sh apply \
  --candidate '<candidate-extraction_skill_library.json>'
```

回滚：

```bash
MyFile/scrip/skillx_library_manage.sh rollback
```

## 11. SkillX 原项目能力是否都具备

`MyFile/SkillX-main` 里保留了 SkillX 原项目主要模块：

```text
core/
data/
extraction/
filtering/
clustering/
expansion/
inference/
pipeline.py
```

原项目能力包括：

- planning skill 提取。
- functional skill 提取。
- atomic skill 提取。
- tool response summary。
- skill filtering。
- skill clustering。
- skill merging。
- iterative skill library update。
- exploratory expansion。
- native inference retrieval。
- pseudo-plan rewrite。
- LLM self-filter。

当前 DeerFlow 运行时主要用：

- native inference retrieval。
- pseudo-plan rewrite。
- LLM self-filter。
- system prompt injection。

当前脚本侧使用：

- trajectory conversion。
- preprocessing。
- SkillX extraction pipeline。
- candidate library generation。
- optional apply。
- A/B eval。

所以答案是：

```text
代码层面 SkillX 大部分功能都在；
DeerFlow 运行时接入的是 SkillX 推理注入；
知识库更新和探索扩展不是自动后台运行，需要脚本触发；
embedding 服务未启动时 native 检索效果不完整。
```

## 12. 当前已知限制

### 12.1 embedding 服务未启动

本节为历史状态。2026-06-30 已改为接入 SiliconFlow embedding API，并构建了本地向量库。新的当前状态见下一节。

## 13. 2026-06-30 SiliconFlow embedding 和向量库接入

本次新增目标：

```text
接入 SiliconFlow 编码模型
构建 SkillX 向量数据库
让 DeerFlow native SkillX 使用真实 embedding similarity
```

### 13.1 当前配置

配置位置：

```text
config.yaml
```

当前 SkillX embedding 配置：

```yaml
skillx:
  embedding_base_url: https://api.siliconflow.cn/v1/embeddings
  embedding_model: Qwen/Qwen3-VL-Embedding-8B
  embedding_timeout: 30
  embedding_api_key_env: SILICONFLOW_API_KEY
  vector_db_path: MyFile/SkillX-main/skillx_db/aeromagnetic-contour/vector-db/deerflow-memory-68417857-siliconflow-qwen3-vl
```

API key 不写入代码或配置。运行前设置环境变量：

```bash
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
```

代码会自动把裸 key 转成：

```text
Authorization: Bearer <key>
```

### 13.2 改动文件

新增或修改：

```text
MyFile/SkillX-main/inference/embedding_service.py
MyFile/SkillX-main/inference/retriever.py
backend/packages/harness/deerflow/skillx/library.py
MyFile/scrip/skillx_build_vector_db.py
MyFile/scrip/skillx_build_vector_db.sh
config.yaml
```

### 13.3 EmbeddingService 当前能力

文件：

```text
MyFile/SkillX-main/inference/embedding_service.py
```

现在支持两种接口：

1. SkillX 原始本地接口：

```text
POST <base_url>/encode
json={"texts": [...], "model": "..."}
```

2. OpenAI-compatible / SiliconFlow 接口：

```text
POST https://api.siliconflow.cn/v1/embeddings
json={"input": [...], "model": "Qwen/Qwen3-VL-Embedding-8B"}
```

如果 endpoint 以 `/embeddings` 结尾，自动走第二种格式。

### 13.4 向量库格式

当前向量库目录：

```text
MyFile/SkillX-main/skillx_db/aeromagnetic-contour/vector-db/deerflow-memory-68417857-siliconflow-qwen3-vl
```

包含：

```text
index.npz
manifest.json
```

当前已构建结果：

```text
model: Qwen/Qwen3-VL-Embedding-8B
base_url: https://api.siliconflow.cn/v1/embeddings
plan_count: 3
skill_count: 3
plan_embedding_shape: [3, 4096]
skill_embedding_shape: [3, 4096]
```

### 13.5 一键构建向量库

脚本：

```text
MyFile/scrip/skillx_build_vector_db.sh
```

用法：

```bash
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
MyFile/scrip/skillx_build_vector_db.sh --probe
```

`--probe` 会先请求一次：

```text
Hello, world!
```

确认返回非零向量，再构建完整库。

成功时会输出：

```text
probe_shape: [1, 4096]
probe_nonzero: true
plan_count: 3
skill_count: 3
```

### 13.6 DeerFlow runtime 如何使用向量库

运行时链路：

```text
config.yaml
  skillx.vector_db_path
        |
        v
backend/packages/harness/deerflow/skillx/library.py
  创建 SkillX native EmbeddingService
  创建 SkillRetriever(vector_db_path=...)
        |
        v
MyFile/SkillX-main/inference/retriever.py
  校验 manifest
  如果 model、plan hash、skill hash 都匹配：
    直接加载 index.npz
  如果不匹配：
    回退为实时 embedding 构建内存索引
```

注意：

- 本地向量库避免了每次对话都重新编码全部 SkillX library。
- 每次新用户 query 仍然需要请求一次 embedding，用于和本地库做相似度计算。
- 如果更新了 `extraction_skill_library.json`，需要重新运行 `skillx_build_vector_db.sh`。

### 13.7 验证结果

构建验证：

```text
probe_shape: [1, 4096]
probe_nonzero: true
plan_embedding_shape: [3, 4096]
skill_embedding_shape: [3, 4096]
```

SkillX 注入预览验证：

```bash
cd backend
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
PATH=/home/djk/.local/bin:$PATH uv run python ../MyFile/scrip/skillx_preview.py \
  "用 X Y Mag0 数据做 IDW 插值、gaussian_grid 平滑、15级 300DPI 等值线图" \
  --model gpt-5.5
```

已观察到 similarity 不再是 0：

```text
Planning reference: smooth existing MagDC contour grid similarity=0.572122
aeromagnetic_idw_smooth_contour similarity=0.378517
```

这说明：

```text
SiliconFlow embedding 接通
本地 SkillX 向量库可加载
native SkillX 检索恢复为真实相似度检索
```

### 13.8 验证命令

```bash
python -m py_compile \
  MyFile/scrip/skillx_build_vector_db.py \
  MyFile/SkillX-main/inference/embedding_service.py \
  MyFile/SkillX-main/inference/retriever.py \
  backend/packages/harness/deerflow/skillx/library.py

cd backend
PATH=/home/djk/.local/bin:$PATH uv run pytest tests/test_skillx_integration.py -q

PATH=/home/djk/.local/bin:$PATH uv run ruff check --select I,F \
  ../MyFile/scrip/skillx_build_vector_db.py \
  ../backend/packages/harness/deerflow/skillx/library.py \
  ../MyFile/SkillX-main/inference/embedding_service.py \
  ../MyFile/SkillX-main/inference/retriever.py
```

结果：

```text
py_compile: passed
pytest tests/test_skillx_integration.py: 8 passed
ruff --select I,F: passed
```

说明：

- 没有对 SkillX 原项目做全文件风格重排。
- SkillX 原文件仍有历史 Python 3.12 类型风格提示，未纳入本次改造范围。

### 13.9 知识库不会自动更新

当前：

```yaml
skillx_learning:
  enabled: false
  auto_export_dialogue: true
  auto_convert_trajectory: true
  auto_run_pipeline: false
  auto_eval_candidate: false
  auto_apply: false
```

也就是说成功轨迹不会自动写入知识库。需要手动运行学习脚本。

### 13.10 预览脚本要用 uv 环境

直接运行：

```bash
python MyFile/scrip/skillx_preview.py ...
```

可能会报：

```text
ModuleNotFoundError: No module named 'yaml'
```

正确方式：

```bash
cd backend
PATH=/home/djk/.local/bin:$PATH uv run python ../MyFile/scrip/skillx_preview.py ...
```

## 14. 复查入口

优先看这些文档：

```text
MyFile/docs/skillx_deerflow_复用检查总说明.md
MyFile/docs/skillx_preprocess_update_20260629.md
MyFile/docs/skillx_mag0_projected_llm_input_text_20260629.md
MyFile/docs/skillx_current_codegraph_overview_20260630.md
```

优先看这些代码：

```text
config.yaml
backend/packages/harness/deerflow/agents/lead_agent/agent.py
backend/packages/harness/deerflow/agents/middlewares/skillx_retrieval_middleware.py
backend/packages/harness/deerflow/skillx/library.py
MyFile/SkillX-main/pipeline.py
MyFile/SkillX-main/inference/retriever.py
MyFile/SkillX-main/inference/plan_rewriter.py
MyFile/SkillX-main/inference/embedding_service.py
MyFile/SkillX-main/extraction/skill_extractor.py
MyFile/scrip/skillx_toggle.py
MyFile/scrip/skillx_preview.py
MyFile/scrip/skillx_build_vector_db.py
MyFile/scrip/skillx_manual_update_oneclick.py
MyFile/scrip/skillx_multi_case_eval.py
```

## 15. 一句话总结

当前 DeerFlow 中的 SkillX 是：

```text
SkillX skill library -> 检索/筛选 -> 一次性注入 system prompt -> 指导 DeerFlow agent 执行
```

它不是新增工具，也不是自动后台学习器。2026-06-30 已接入 SiliconFlow embedding 并构建本地向量库；当前 native SkillX 可以用真实 embedding similarity 检索，但更新知识库后需要重新构建向量库。
