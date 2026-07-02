# Module: aeromagnetic

## 1. Module boundary

- Solves: JSON-driven aeromagnetic filtering, interpolation and plotting tasks in one standard module stack.
- Does not solve: agent routing policy, Web page rendering, database persistence, or direct operator exposure.
- Target users: geoscience exploration operators who need repeatable CSV-to-result processing.
- Related workflow: `workflows/aeromagnetic_processing_v1.yaml`.

This module keeps the legacy capability sources in one module instead of
splitting them into separate business modules. `Plot_pipline` code remains
under the operator layer with its existing subfolder organization preserved.

## 2. User tasks

| Task | Input | Output | Acceptance |
|---|---|---|---|
| Filtering | `Input/hc_grid.csv` or compatible grid CSV | filtered CSV and structured summary | JSON job returns `status: success`, row count, provenance and `error_code` |
| Interpolation | `Input/hc.csv` or compatible point CSV | grid CSV | JSON job returns output CSV, method, interpolated columns and tool version |
| Plotting/data extraction | `Input/hc.csv`, `Input/hc_grid.csv` or compatible CSV | extracted table, PNG/SVG/HTML/summary as requested | JSON job returns declared outputs, input mapping, parameters and status |

## 3. Professional process

- Process source: legacy `skills/Plot_pipline`, `skills/scatter-muti`, `skills/Filtering-skills` and `skills/interpolation-json`, wrapped through module tools.
- Key assumptions: source CSV columns are explicitly mapped in the job JSON; raw files under `Input/` are read-only.
- Required data: CSV with declared coordinate and value columns.
- Optional data: style parameters, filter method options, interpolation method options and output format choices.
- Human review points: overwrite of existing outputs, destructive data operations, large output generation, non-default professional parameters and low-quality input data.

## 4. Data governance

- Raw data policy: read-only by default.
- Invalid record handling: flag/report through tool failure or structured summary; physical deletion requires confirmation.
- Output provenance fields: job file, input files, output files, parameters, tool version, workflow version when run through workflow, status and error code.
- Irreversible actions: require human confirmation before execution.

## 5. Operators

| Operator area | Location | Reuse level | Tests |
|---|---|---|---|
| Plot pipeline and plotting functions | `operators/plot_pipline/` | module | covered by module tool tests and legacy Plot_pipline smoke tests |
| Filtering primitives | `operators/filtering/` | module | covered by module filtering tool tests and legacy filtering smoke tests |
| Interpolation implementation reuse | `operators/plot_pipline/` | module | covered by module interpolation tool tests and legacy interpolation tests |

Operators are internal implementation code. Agent and Web surfaces must call
workflow, skill or tool references instead of files under `operators/`.

## 6. Tools

| Tool | Schema | Inputs | Outputs | Errors/logs | Tests |
|---|---|---|---|---|---|
| `tools/plotting/run_from_json.py` | `tools/plotting/tool.yaml` | JSON job, CSV input | extracted tables and/or plot files | structured JSON with status, tool version and `error_code` | `tests/tool/` and `skills/Plot_pipline/tests/` |
| `tools/filtering/run_from_json.py` | `tools/filtering/tool.yaml` | JSON job, grid CSV | filtered CSV | structured JSON with steps, provenance and `error_code` | `tests/tool/` and `skills/Filtering-skills/tests/` |
| `tools/interpolation/run_from_json.py` | `tools/interpolation/tool.yaml` | JSON job, point CSV | grid CSV | structured JSON with method, columns, tool version and `error_code` | `tests/tool/` and `skills/interpolation-json/tests/` |

Each tool folder contains an `examples/` directory using repo data under
`Input/`.

## 7. Skills

| Skill | Tools | Preconditions | Outputs | Tests |
|---|---|---|---|---|
| `skills/Plot_pipline/SKILL.md` | `tools/plotting` | plotting or extraction requested, input columns known | plot/extract summary | `tests/skill/test_skill_docs.py`, Plot_pipline smoke tests |
| `skills/scatter-muti/SKILL.md` | `tools/plotting` | multi-batch scatter requested, batch fields known | scatter outputs and summary | `tests/skill/test_skill_docs.py`, scatter smoke tests |
| `skills/Filtering-skills/SKILL.md` | `tools/filtering` | filtering requested and method selected | filtered CSV summary | `tests/skill/test_skill_docs.py`, filtering smoke tests |
| `skills/interpolation-json/SKILL.md` | `tools/interpolation` | interpolation requested, coordinates and value columns known | grid CSV summary | `tests/skill/test_skill_docs.py`, interpolation tests |

Skills describe judging and orchestration: applicable tasks, preconditions,
tool calls, parameter sources, skip rules, human confirmation, failure
handling, outputs and test examples. They must not contain low-level
algorithms, database details or page rendering logic.

## 8. Workflows

| Workflow | Version | Steps | Review points | Tests |
|---|---|---|---|---|
| `workflows/aeromagnetic_processing_v1.yaml` | `v0.1.0` | filtering -> interpolation -> plotting | optional step skip, parameter review, irreversible actions | `tests/workflow/` and tool example runs |

`workflow.yaml` remains the process source of truth. Prompts may render this
workflow but must not become the only workflow definition.

## 9. Web buttons

No module-specific Web button file is added in this slice. Future Web buttons
must target the workflow, skills or the three tool scripts above and must not
call operators directly.

| Button | Target | Confirmation | Outputs |
|---|---|---|---|
| Filtering button | `tools/filtering/run_from_json.py` or filtering skill | overwrite/destructive action | filtered CSV and log |
| Interpolation button | `tools/interpolation/run_from_json.py` or interpolation skill | non-default interpolation, overwrite | grid CSV and log |
| Plotting button | `tools/plotting/run_from_json.py` or plotting skill | large output, overwrite | image/table outputs and log |
| Full workflow button | `workflows/aeromagnetic_processing_v1.yaml` | workflow review points | chained step outputs |

## 10. Agent routing

| Intent | Target workflow/skill/tool | Refusal boundary | Tests |
|---|---|---|---|
| Run full aeromagnetic processing | `workflows/aeromagnetic_processing_v1.yaml` | missing input mapping or irreversible action without confirmation | workflow and module tests |
| Filter grid data | `skills/Filtering-skills/SKILL.md` or `tools/filtering/run_from_json.py` | direct operator call, destructive raw-data edit | filtering tool tests |
| Interpolate point data | `skills/interpolation-json/SKILL.md` or `tools/interpolation/run_from_json.py` | missing coordinate/value columns | interpolation tool tests |
| Draw or extract plotting data | `skills/Plot_pipline/SKILL.md`, `skills/scatter-muti/SKILL.md` or `tools/plotting/run_from_json.py` | unsupported output or missing field mapping | plotting tool tests |

## 11. Evidence and uncertainty

- Evidence required for conclusions: input file names, field mapping, method, parameters, generated outputs and tool/workflow version.
- Data gaps to report: missing coordinate/value columns, invalid numeric values, sparse points, failed interpolation and incomplete outputs.
- Uncertainty statement format: state method, parameter choices, data limits and whether human review is required.
- Recommended verification: inspect generated CSV/plots, compare row counts, and rerun the JSON job from the recorded provenance.

## 12. Stage-gate status

| Gate | Status | Evidence |
|---|---|---|
| G0 Module initiation | pass | single `modules/aeromagnetic/` boundary documented |
| G4 Tool decomposition | pass | three task-script tool folders: plotting, filtering, interpolation |
| G5 Tool development | pass | JSON-driven scripts, schemas, examples and tests |
| G6 Skill development | pass | four SKILL.md files define orchestration sections |
| G8 Agent integration | partial | routing boundary documented; no direct operator exposure |
| G9 Joint acceptance | partial | command-line verification complete for this slice; Web binding remains future work |

## 13. Acceptance status

- [x] Tool tests pass.
- [x] Skill documentation tests pass.
- [x] Workflow references are consistent.
- [ ] Agent route tests pass. Not added in this slice.
- [ ] Web tests pass. No Web button implementation in this slice.
- [x] Web and Agent execution boundary is documented as the same stack.
- [x] Logs/provenance can reproduce results from JSON jobs.
- [x] Risky actions require confirmation in skill/workflow rules.

## 14. Agent workflow notes

Agents should treat the skill and workflow files as the routing source of truth.
Do not call `operators/` directly. Use JSON jobs with the public runners:

```bash
PYTHONPATH=/home/djk/桌面/hzwork/plot-skills /home/djk/miniconda3/bin/python tools/plotting/run_from_json.py --job <plot-job.json>
PYTHONPATH=/home/djk/桌面/hzwork/plot-skills /home/djk/miniconda3/bin/python tools/interpolation/run_from_json.py --job <interpolation-job.json>
```

For raw point data that needs contour output, use this route:

```text
Plot_pipline data_extract
  -> extracted_values.csv with x,y,value
  -> plot_scatter_values / plot_track_scatter / plot_original_sample_scatter
  -> interpolation-json interpolate_grid
  -> Plot_pipline plot_contour_map
```

Do not treat a point table or extracted three-column CSV as `grid_csv`.
If the user asks for a contour map from point data, ask or confirm the
interpolation step first. If the value column is unclear, list candidate
numeric columns and wait for confirmation instead of guessing from names such
as `value`, `plot_value`, `MagF0` or `MagCompFilter0`.

For the Longyou Xikou test data, the confirmed mapping is:

| Source file | X | Y | Value |
|---|---|---|---|
| `Input/龙游溪口-原始数据/机动补偿合并主文件.csv` | `X` | `Y` | `MagF0` |

`data_extract` standardizes that mapping to `x,y,value`; downstream jobs must
use `value` as the extracted `MagF0`. The verified preview run lives under:

```text
Output/deerflow/longyou_workflow_test/workflow_v2/
```

The v2 preview uses IDW interpolation (`power=2`, `neighbors=12`,
`60 x 60`) before contour plotting. A cubic preview was able to run, but it
overshot the source value range on this dataset, so IDW is the safer default
for quick agent validation. Formal deliverables still need human review of
interpolation method, units, coordinate meaning, title and color scale.
