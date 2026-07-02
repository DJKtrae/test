# DeerFlow SkillX Integration

This integration lets DeerFlow consume a SkillX `extraction_skill_library.json`
as lightweight runtime context. It does not replace DeerFlow native `SKILL.md`
skills and it does not add new tools. On each model call, DeerFlow reads the
latest visible user task, retrieves matching SkillX entries, and injects the
matching skills as hidden context.

## Files Added

- `backend/packages/harness/deerflow/skillx/library.py`
- `backend/packages/harness/deerflow/agents/middlewares/skillx_retrieval_middleware.py`
- `backend/tests/test_skillx_integration.py`

One existing file is changed to register the middleware:

- `backend/packages/harness/deerflow/agents/lead_agent/agent.py`

## GitHub Install

On another computer, install from the branch or commit that contains this
integration:

```powershell
git clone <your-deerflow-repo-url> deer-flow
cd deer-flow
git checkout <branch-or-commit-with-skillx>
cd backend
uv sync
```

If `uv` is not on `PATH` after installation, open a new terminal or add the
WinGet links directory to the current session:

```powershell
$env:Path = "$env:USERPROFILE\AppData\Local\Microsoft\WinGet\Links;$env:Path"
```

## Manual Patch Install

If you only have the packaged zip, copy or apply the included patch into a clean
DeerFlow checkout, then run:

```powershell
cd D:\path\to\deer-flow\backend
uv sync
uv run pytest tests/test_skillx_integration.py
```

## Configuration

Add this block to `config.yaml` in the DeerFlow project root. `config.yaml` is
intentionally git-ignored, so this is a per-machine runtime setting.

```yaml
skillx:
  enabled: true
  library_path: skillx_output/extraction_skill_library.json
  max_skills: 4
  max_chars_per_skill: 1600
  min_score: 1
```

`library_path` can be absolute, or relative to either the backend working
directory or the project root. For example, these both work:

```yaml
library_path: skillx_output/extraction_skill_library.json
library_path: D:/Agent/DeerFlow/skillx_output/extraction_skill_library.json
```

Expected SkillX output shape:

```json
{
  "skills": {
    "planning": {},
    "functional": [
      {
        "name": "extract_invoice_total",
        "document": "Skill description",
        "content": "Reusable procedure",
        "tools": ["ocr.extract"]
      }
    ],
    "atomic": []
  }
}
```

## Run

Terminal TUI:

```powershell
cd D:\path\to\deer-flow\backend
$env:PYTHONUTF8="1"
uv run deerflow --tui
```

Headless smoke test:

```powershell
cd D:\path\to\deer-flow\backend
$env:PYTHONUTF8="1"
uv run deerflow --print "只回答 OK"
```

## Verification

Run the targeted tests:

```powershell
cd D:\path\to\deer-flow\backend
$env:PYTHONUTF8="1"
uv run pytest tests/test_skillx_integration.py tests/test_client.py::TestClientInit tests/test_slash_skills.py
uv run ruff check packages/harness/deerflow/skillx/library.py packages/harness/deerflow/agents/middlewares/skillx_retrieval_middleware.py tests/test_skillx_integration.py
```

Expected result on this machine:

- `36 passed`
- `ruff`: `All checks passed!`

## Current Scope

This is the first-phase, low-risk integration:

- SkillX JSON is retrieved by user-task keyword overlap.
- Matching SkillX skills are injected as hidden context.
- DeerFlow native tools and `SKILL.md` registry are unchanged.
- No SkillX workflow DSL execution is performed yet.

Future stronger integration can add:

- DeerFlow tool schema export into SkillX.
- SkillX exporter to DeerFlow native skill registry.
- Workflow/template validation and dry-run.
- Planner-level expansion of SkillX skills into DeerFlow nodes.
