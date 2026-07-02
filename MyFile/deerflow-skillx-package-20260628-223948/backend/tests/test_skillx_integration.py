import json
from types import SimpleNamespace

from langchain.agents.middleware.types import ModelRequest
from langchain_core.messages import HumanMessage

from deerflow.agents.middlewares.skillx_retrieval_middleware import SkillXRetrievalMiddleware
from deerflow.skillx.library import config_from_app_config, load_matching_prompt_section


def _write_library(path):
    payload = {
        "version": "1.0",
        "benchmark": "deeflow2",
        "skills": {
            "planning": {
                "invoice extraction": {
                    "task": "invoice extraction",
                    "plan": "Find invoice total, validate currency, export table.",
                    "metadata": {},
                }
            },
            "functional": [
                {
                    "name": "extract_invoice_total",
                    "document": "Use OCR output to extract invoice totals and taxes.",
                    "content": "Call ocr.extract, then spreadsheet.write.",
                    "tools": ["ocr.extract", "spreadsheet.write"],
                    "metadata": {"skill_type": "functional"},
                }
            ],
            "atomic": [
                {
                    "name": "ocr.extract",
                    "document": "OCR works best after checking document orientation.",
                    "content": "Pass the original PDF path.",
                    "tools": ["ocr.extract"],
                    "metadata": {"skill_type": "atomic"},
                }
            ],
        },
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_config_from_app_config_defaults_disabled_for_missing_or_mock_config():
    assert config_from_app_config(None).enabled is False
    assert config_from_app_config(SimpleNamespace(skillx=object())).enabled is False


def test_load_matching_prompt_section_formats_relevant_skillx_entries(tmp_path, monkeypatch):
    library_path = tmp_path / "extraction_skill_library.json"
    _write_library(library_path)
    monkeypatch.chdir(tmp_path)

    app_config = SimpleNamespace(
        skillx={
            "enabled": True,
            "library_path": "extraction_skill_library.json",
            "max_skills": 2,
            "max_chars_per_skill": 300,
        }
    )

    section = load_matching_prompt_section("extract invoice total with OCR", app_config)

    assert "<skillx_context>" in section
    assert "extract_invoice_total" in section
    assert "ocr.extract" in section
    assert "spreadsheet.write" in section


def test_skillx_retrieval_middleware_appends_hidden_context(tmp_path, monkeypatch):
    library_path = tmp_path / "extraction_skill_library.json"
    _write_library(library_path)
    monkeypatch.chdir(tmp_path)
    app_config = SimpleNamespace(skillx={"enabled": True, "library_path": str(library_path)})
    middleware = SkillXRetrievalMiddleware(app_config=app_config)
    request = ModelRequest(
        model=object(),
        messages=[HumanMessage(content="Please extract the invoice total")],
        state={},
    )
    captured = []

    result = middleware.wrap_model_call(request, lambda req: captured.append(req) or "ok")

    assert result == "ok"
    assert len(captured) == 1
    assert len(captured[0].messages) == 2
    context = captured[0].messages[-1]
    assert context.additional_kwargs["hide_from_ui"] is True
    assert "skillx_context" in context.content
    assert "extract_invoice_total" in context.content


def test_skillx_retrieval_middleware_noops_when_disabled(tmp_path):
    app_config = SimpleNamespace(skillx={"enabled": False, "library_path": str(tmp_path / "missing.json")})
    middleware = SkillXRetrievalMiddleware(app_config=app_config)
    request = ModelRequest(
        model=object(),
        messages=[HumanMessage(content="extract invoice total")],
        state={},
    )
    captured = []

    middleware.wrap_model_call(request, lambda req: captured.append(req) or "ok")

    assert captured[0].messages == request.messages
