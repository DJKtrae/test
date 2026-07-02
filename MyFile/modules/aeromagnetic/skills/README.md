# Skills 总览

`.claude/skills/` 目录下共有 **17 个 Skill**，按功能分为以下几类。

---

## 航磁数据处理链

### load-aeromagnetic-data
航磁数据加载入口。从指定目录加载测线/网格/基站数据，自动识别 CSV/TXT 格式，清理列名，按文件名提取 sortie_id 分组，输出 `_survey.json` 等中间文件供下游 Skill 使用。支持 `input_type` 参数适配所有处理阶段（日变改正、IGRF、机动补偿、调平、网格）。

### geophysics-aeromagnetic-diurnal-correction-skill
日变改正。读入日变基站与测线数据，解析时间与磁场观测字段，执行时间插值，计算日变基值，实施飞行磁测总场改正。输出 `MagDC`（corrected_total_field）。流程按 Tool 1→5 原子化分步执行。

### geophysics-aeromagnetic-maneuver-compensation
飞机磁干扰补偿（机动补偿/航向校正）。基于 Tolles-Lawson TL18 模型消除飞机机动引起的恒定磁化、感应磁化和涡流磁化干扰。支持两种模式：系数文件模式（直接使用光泵 19 系数和磁通门 FOM 12 系数）或标定飞行模式（从标定飞行数据自主拟合系数）。输出 `Rb_Comp` 及标定后磁通门三分量（FluxgateX/Y/Z_cali, FluxgateTF_cali）。

### geophysics-aeromagnetic-igrf-correction
IGRF-14 正常场改正。调用国际地磁参考场模型（ppigrf）计算各测点的理论磁场三分量，推导总场 F、水平分量 H、磁偏角 DEC、磁倾角 INC。输出 `△T`（磁异常 = 观测值 − IGRF_F）和 `ΔT_D`（去趋势磁异常 = △T − median(△T)）。

### geophysics-aeromagnetic-leveling
磁力调平。消除主测线与切割线在交叉点处的系统偏差。支持 5 种方法：切割线多项式平差（默认）、微调平（高通滤波去条带）、中值滤波去趋势、稳健多项式拟合（RANSAC/Huber）、频率域滤波。不修改原始磁异常列，新增 `ΔT_L`（调平值）和 `ΔT_LD`（去趋势调平值）。

### geophysics-aeromagnetic-rtp-correction
化极处理（Reduction to Pole）。将倾斜磁化的磁异常转换为垂直磁化响应，消除磁倾角/磁偏角引起的异常不对称性。支持 6 种方法：标准 FFT、Tikhonov 正则化 FFT（默认推荐）、维纳滤波、低纬度改进型、空间域卷积、等效源。自动通过 IGRF-14 计算磁倾角/磁偏角。输入网格数据（GeoTIFF 或 CSV），输出化极网格。

### geophysics-aeromagnetic-continuation
向上/向下延拓。通过频率域滤波将观测面磁异常延拓到不同高度。支持 4 种方法：标准 FFT、正则化 FFT、限带 FFT、空间卷积。向上延拓使用低通滤波平滑去噪（`H(k) = exp(-dz·|k|)`），向下延拓使用高通滤波恢复细节（需正则化防噪声放大）。

---

## 测线 QC 编排

以下三个 Skill 是编排层（DeerFlow），负责选择与排序 QC Tool、检查前置条件、处理跳过规则和人工审核门。底层 QC 算法由各自的 `tools/` 子目录实现。

### geophysics-aeromagnetic-line-cleaning
测线清洗编排。按飞行姿态/高度 QC → 导航质量 QC → 时间序列 QC 的顺序编排清洗流程。

### geophysics-aeromagnetic-line-trimming
测线裁剪编排。编排线候选检测 → 转弯裁剪 → 磁信号/补偿一致性 QC → 线拼接 → 终端裁剪 → 最终 QA 的完整裁剪流程。

### geophysics-aeromagnetic-survey-line-assembly
测区线组装编排。合并多架次裁剪输出，分配测区级线 ID，标记重叠重复，记录对齐诊断信息。

---

## 滤波与插值

### Filtering-skills
航磁滤波。通过 JSON job 文件驱动的滤波流水线，配合 Plot_pipline 做等值线图验证。支持三类滤波：
- **cleaning**：中值滤波（单点尖峰）、Hampel 滤波（稳健异常替换）、小波去噪、值域过滤
- **smoothing**：高斯网格平滑、中值网格平滑、Savitzky-Golay 滤波
- **frequency**：Butterworth 低通/高通/带通滤波（零相位 filtfilt）

### interpolation-json
JSON 驱动插值。针对 CSV 数据按列执行空间插值，支持 IDW、cubic、SPL、kriging 等方法，兼容 Plot_pipline 的插值实现。通过 JSON 配置文件驱动，不内嵌算法。

---

## 可视化

### Plot_pipline
三类绘图 job：
1. **等值线图** — grid_csv 直接绘图，或原始表→提取→网格化→绘图。支持手动分级、自定义配色、地图版式、化探/航磁模板
2. **散点图** — 三列 CSV 按值映射颜色和大小，支持采样点、异常点可视化
3. **折线/曲线图** — 日变曲线、校正曲线、剖面曲线、经纬度坐标/轨迹图

### scatter-muti
多批次散点/轨迹叠加绘图。将多个文件/架次/批次的数据叠加在同一图中，按批次区分颜色，输出交互 HTML（悬停显示批次信息）。适合对比不同飞行架次的空间分布。

---

## 目录结构约定

多数 Skill 遵循统一组织：

| 目录 | 用途 |
|------|------|
| `SKILL.md` | Skill 描述、参数表、调用示例（Claude 读取的入口文档） |
| `scripts/` | 原子化 Tool 调用函数，每个 Tool 一个 `.py` 文件 |
| `functions/` | 底层纯函数，无 IO/DB 依赖，可独立测试 |
| `tools/` | 各 Tool 的 JSON 参数元数据（参数签名、默认值、输出 schema） |
| `references/` | 算法参考文献 |
| `templates/` | 输出模板 |
| `examples/` | 示例 job 配置文件 |
