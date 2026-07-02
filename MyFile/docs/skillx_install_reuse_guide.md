# SkillX 安装接入复用教程

更新时间：2026-06-30

适用仓库：

```text
/home/djk/桌面/AgentA/deerflow
```

本文档用于以后复用检查 SkillX 在 DeerFlow 中的完整安装、配置、向量库构建、开关、测试、学习更新和回滚流程。

## 1. 当前能力

当前 DeerFlow 已接入 SkillX：

- SkillX 检索结果注入 `system_message`。
- 同一用户轮次只注入一次。
- 支持 SkillX native inference：
  - planning skill retrieval
  - pseudo-plan rewrite
  - functional / atomic skill retrieval
  - LLM self-filter
  - final `<skillx>` prompt injection
- 支持 SiliconFlow embedding：
  - endpoint: `https://api.siliconflow.cn/v1/embeddings`
  - model: `Qwen/Qwen3-VL-Embedding-8B`
- 支持本地向量库：
  - 避免每次对话重新编码整个 skill library。
  - 每次新任务仍需要编码 query。
- 支持 DeerFlow 对话导出、SkillX trajectory 预处理、候选库提取、A/B 真实评测。
- 已修复 `/home/...` 和 `/mnt/agent-a/...` 的写入路径权限问题。

## 2. 目录结构

关键目录：

```text
MyFile/SkillX-main/
MyFile/SkillX-main/skillx_db/aeromagnetic-contour/
MyFile/scrip/
MyFile/docs/
MyFile/docs/对话/
backend/packages/harness/deerflow/skillx/
backend/packages/harness/deerflow/agents/middlewares/
```

当前配置库：

```text
MyFile/SkillX-main/skillx_db/aeromagnetic-contour/deerflow-memory-68417857/extraction_skill_library.json
```

当前向量库：

```text
MyFile/SkillX-main/skillx_db/aeromagnetic-contour/vector-db/deerflow-memory-68417857-siliconflow-qwen3-vl/
```

向量库文件：

```text
index.npz
manifest.json
```

## 3. DeerFlow 配置

配置文件：

```text
config.yaml
```

核心配置：

```yaml
skillx:
  enabled: true
  library_path: MyFile/SkillX-main/skillx_db/aeromagnetic-contour/deerflow-memory-68417857/extraction_skill_library.json
  max_skills: 2
  max_chars_per_skill: 500
  max_total_chars: 900
  min_score: 1
  include_score: false
  include_type: false
  prefer_compact: true
  native_inference: true
  skillx_root: MyFile/SkillX-main
  benchmark: appworld
  embedding_base_url: https://api.siliconflow.cn/v1/embeddings
  embedding_model: Qwen/Qwen3-VL-Embedding-8B
  embedding_timeout: 30
  embedding_api_key_env: SILICONFLOW_API_KEY
  vector_db_path: MyFile/SkillX-main/skillx_db/aeromagnetic-contour/vector-db/deerflow-memory-68417857-siliconflow-qwen3-vl
  similarity_threshold: 0.0
  top_k_plans: 3
  skills_per_step: 4
  max_candidate_skills: 12
  enable_plan_rewrite: true
  enable_self_filter: true
```

不要把 API key 写入配置文件。使用环境变量：

```bash
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
```

## 4. 开启和关闭

查看状态：

```bash
python MyFile/scrip/skillx_toggle.py status
```

开启：

```bash
python MyFile/scrip/skillx_toggle.py on
```

关闭：

```bash
python MyFile/scrip/skillx_toggle.py off
```

关闭后等价于 DeerFlow 不挂载 SkillX middleware，不会注入 `<skillx>`。

## 5. 构建向量库

脚本：

```text
MyFile/scrip/skillx_build_vector_db.sh
```

用法：

```bash
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
MyFile/scrip/skillx_build_vector_db.sh --probe
```

`--probe` 会先编码 `Hello, world!`，确认 embedding 服务返回非零向量，再构建完整向量库。

成功输出应包含：

```text
probe_shape: [1, 4096]
probe_nonzero: true
plan_embedding_shape: [3, 4096]
skill_embedding_shape: [3, 4096]
```

如果更新了 `extraction_skill_library.json`，必须重新构建向量库。

## 6. 查看 SkillX 会注入什么

必须使用 backend 的 `uv` 环境：

```bash
cd backend
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
PATH=/home/djk/.local/bin:$PATH uv run python ../MyFile/scrip/skillx_preview.py \
  "用 X Y Mag0 数据做 IDW 插值、gaussian_grid 平滑、15级 300DPI 等值线图" \
  --model gpt-5.5
```

正常结果会包含真实 similarity，例如：

```text
Planning reference: smooth existing MagDC contour grid similarity=...
- aeromagnetic_idw_smooth_contour ... similarity=...
```

如果 similarity 全是 `0.000000`，通常说明 embedding 服务失败或向量库不可用。

## 7. 权限路径修复

问题：

DeerFlow `write_file` 工具原本只接受 sandbox 虚拟路径，例如：

```text
/mnt/agent-a/deerflow/...
```

模型有时会根据用户输入写宿主机路径：

```text
/home/djk/桌面/AgentA/deerflow/...
```

这会触发：

```text
Permission denied writing to file
```

修复：

`backend/packages/harness/deerflow/sandbox/tools.py` 会把已配置 custom mount 覆盖的宿主路径自动规范化为 container path。

例如：

```text
/home/djk/桌面/AgentA/deerflow/MyFile/...
```

会映射为：

```text
/mnt/agent-a/deerflow/MyFile/...
```

该修复只对 `config.yaml -> sandbox.mounts` 已配置的目录生效，不放开任意宿主机路径。

验证：

```bash
cd backend
PATH=/home/djk/.local/bin:$PATH uv run pytest tests/test_sandbox_tools_security.py -q
```

当前结果：

```text
117 passed
```

## 8. 真实 A/B 对比

### 8.1 命令

推荐分别跑 on/off，避免某一侧卡住导致整体 summary 不落盘。

SkillX on：

```bash
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
MyFile/scrip/skillx_multi_case_eval.sh \
  --trials 1 \
  --cases on \
  --input-csv '/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic/Input/补偿-滤波_2.1-2.8_合并.csv' \
  --x-column X \
  --y-column Y \
  --value-column Mag0 \
  --output-stem mag0 \
  --output-prefix skillx_siliconflow_permission_fix_20260630 \
  --model gpt-5.5 \
  --recursion-limit 100
```

SkillX off：

```bash
MyFile/scrip/skillx_multi_case_eval.sh \
  --trials 1 \
  --cases off \
  --input-csv '/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic/Input/补偿-滤波_2.1-2.8_合并.csv' \
  --x-column X \
  --y-column Y \
  --value-column Mag0 \
  --output-stem mag0 \
  --output-prefix skillx_siliconflow_off_20260630 \
  --model gpt-5.5 \
  --recursion-limit 100
```

### 8.2 当前对比结果

数据源：

```text
/home/djk/桌面/AgentA/deerflow/MyFile/modules/aeromagnetic/Input/补偿-滤波_2.1-2.8_合并.csv
```

任务：

```text
X/Y/Mag0 -> IDW 插值 -> gaussian_grid sigma=1.0 -> 15 级 300 DPI PNG 等值线图
```

| case | runs | success_rate | total_tokens | input_tokens | output_tokens | tool_calls | tool_results | failed_tool_results | elapsed_sec |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SkillX on | 1 | 1.00 | 73994 | 71775 | 2219 | 16 | 8 | 0 | 128.97 |
| SkillX off | 1 | 1.00 | 76920 | 75160 | 1760 | 22 | 11 | 0 | 111.36 |

结论：

- 本轮 on/off 都成功。
- SkillX on 少用了 `2926` total tokens。
- SkillX on 少了 `6` 次 tool calls。
- SkillX on 少了 `3` 个 tool results。
- 两者失败工具数都是 `0`。
- off 更快一些，本轮少约 `17.61s`。
- 单轮结果只能说明当前任务上 SkillX 可用且工具调用更收敛；要做严格结论，建议 `--trials 3` 或更多。

结果文件：

```text
MyFile/docs/对话/skillx_siliconflow_permission_fix_20260630-multi-summary.json
MyFile/docs/对话/skillx_siliconflow_off_20260630-multi-summary.json
```

## 9. 对话和全链路审计

修复后 on 的全链路审计文档：

```text
MyFile/docs/对话/skillx_siliconflow_permission_fix_20260630_full_chain.md
```

内容包括：

- 权限修复说明。
- SkillX native retrieved plans。
- pseudo-plan。
- candidate skills。
- self-filter 后 skills。
- 最终 `<skillx>` 注入文本。
- DeerFlow 全部用户 / 大模型 / 工具消息。
- 工具结果和最终输出。

## 10. 学习更新 SkillX 知识库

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

应用新库后必须重建向量库：

```bash
export SILICONFLOW_API_KEY='你的 SiliconFlow key'
MyFile/scrip/skillx_build_vector_db.sh --probe
```

## 11. 管理和回滚知识库

查看当前配置库：

```bash
MyFile/scrip/skillx_library_manage.sh status
```

备份：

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

## 12. 常用验证

```bash
python -m py_compile \
  MyFile/scrip/skillx_build_vector_db.py \
  MyFile/scrip/deerflow_dialogue_to_skillx_trajectory.py \
  MyFile/scrip/skillx_manual_update_oneclick.py \
  MyFile/SkillX-main/inference/embedding_service.py \
  MyFile/SkillX-main/inference/retriever.py \
  MyFile/SkillX-main/extraction/skill_extractor.py \
  backend/packages/harness/deerflow/skillx/library.py \
  backend/packages/harness/deerflow/sandbox/tools.py

cd backend
PATH=/home/djk/.local/bin:$PATH uv run pytest tests/test_skillx_integration.py tests/test_sandbox_tools_security.py -q

PATH=/home/djk/.local/bin:$PATH uv run ruff check --select I,F \
  ../MyFile/scrip/skillx_build_vector_db.py \
  ../backend/packages/harness/deerflow/skillx/library.py \
  ../backend/packages/harness/deerflow/sandbox/tools.py \
  ../backend/tests/test_skillx_integration.py \
  ../backend/tests/test_sandbox_tools_security.py \
  ../MyFile/SkillX-main/inference/embedding_service.py \
  ../MyFile/SkillX-main/inference/retriever.py
```

当前关键验证：

```text
tests/test_skillx_integration.py: 8 passed
tests/test_sandbox_tools_security.py: 117 passed
```

## 13. GitHub 提交前检查

不要提交：

- API key。
- 临时大输出目录。
- 与 SkillX 无关的前端/auth 改动。

提交前检查：

```bash
git status --short
rg -n 'sk-[A-Za-z0-9]+' .
```

本次 API key 只应通过环境变量使用，不应写入仓库文件。

## 14. 复用流程摘要

新机器或新 checkout 复用时：

1. 确认 `MyFile/SkillX-main` 存在。
2. 确认 `config.yaml -> skillx` 配置存在。
3. 设置 `SILICONFLOW_API_KEY`。
4. 构建向量库：

```bash
MyFile/scrip/skillx_build_vector_db.sh --probe
```

5. 打开 SkillX：

```bash
python MyFile/scrip/skillx_toggle.py on
```

6. 预览注入：

```bash
cd backend
PATH=/home/djk/.local/bin:$PATH uv run python ../MyFile/scrip/skillx_preview.py "用 X Y Mag0 画平滑等值线图" --model gpt-5.5
```

7. 跑 A/B：

```bash
MyFile/scrip/skillx_multi_case_eval.sh --trials 1 --cases both ...
```

若 both 卡住，可分别跑 `--cases on` 和 `--cases off`。
