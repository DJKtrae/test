import asyncio
import json
from types import SimpleNamespace

from langchain.agents.middleware.types import ModelRequest
from langchain_core.messages import HumanMessage, SystemMessage

import deerflow.agents.middlewares.skillx_retrieval_middleware as skillx_middleware_module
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


def _write_split_skillx_library(path):
    path.mkdir()
    (path / "func_atomic_skills.json").write_text(
        json.dumps(
            [
                {
                    "option": "add",
                    "skill": {
                        "name": "spotify find most liked song",
                        "document": "Finds the song with the highest like count.",
                        "content": "Call spotify.show_song and compare like_count.",
                        "tools": ["apis.spotify.show_song"],
                    },
                }
            ]
        ),
        encoding="utf-8",
    )
    (path / "plan.json").write_text(
        json.dumps(
            {
                "plan": {
                    "Find my most liked Spotify song": "# step 1: Authenticate. # step 2: Compare liked songs."
                }
            }
        ),
        encoding="utf-8",
    )


def test_config_from_app_config_defaults_disabled_for_missing_or_mock_config():
    assert config_from_app_config(None).enabled is False
    assert config_from_app_config(SimpleNamespace(skillx=object())).enabled is False


def test_config_from_app_config_parses_native_inference_options():
    config = config_from_app_config(
        SimpleNamespace(
            skillx={
                "enabled": True,
                "library_path": "library.json",
                "native_inference": True,
                "skillx_root": "MyFile/SkillX-main",
                "embedding_base_url": "http://127.0.0.1:7001",
                "embedding_model": "test-embedding",
                "embedding_timeout": 9,
                "similarity_threshold": 0.12,
                "top_k_plans": 4,
                "skills_per_step": 5,
                "max_candidate_skills": 9,
                "enable_plan_rewrite": False,
                "enable_self_filter": False,
            }
        )
    )

    assert config.native_inference is True
    assert config.skillx_root == "MyFile/SkillX-main"
    assert config.embedding_base_url == "http://127.0.0.1:7001"
    assert config.embedding_model == "test-embedding"
    assert config.embedding_timeout == 9
    assert config.similarity_threshold == 0.12
    assert config.top_k_plans == 4
    assert config.skills_per_step == 5
    assert config.max_candidate_skills == 9
    assert config.enable_plan_rewrite is False
    assert config.enable_self_filter is False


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
            "max_total_chars": 900,
        }
    )

    section = load_matching_prompt_section("extract invoice total with OCR", app_config)

    assert "<skillx>" in section
    assert "extract_invoice_total" in section
    assert "ocr.extract" in section
    assert "spreadsheet.write" in section
    assert "<score>" not in section
    assert "<type>" not in section


def test_load_matching_prompt_section_supports_skillx_split_directory(tmp_path):
    library_dir = tmp_path / "vanilla-iter3"
    _write_split_skillx_library(library_dir)
    app_config = SimpleNamespace(skillx={"enabled": True, "library_path": str(library_dir)})

    section = load_matching_prompt_section("spotify most liked song", app_config)

    assert "skillx" in section
    assert "spotify find most liked song" in section
    assert "apis.spotify.show_song" in section


def test_load_matching_prompt_section_respects_total_character_budget(tmp_path):
    library_path = tmp_path / "extraction_skill_library.json"
    _write_library(library_path)
    app_config = SimpleNamespace(
        skillx={
            "enabled": True,
            "library_path": str(library_path),
            "max_total_chars": 160,
            "max_chars_per_skill": 1000,
            "min_score": 1,
        }
    )

    section = load_matching_prompt_section("extract invoice total with OCR", app_config)

    assert len(section) <= 160
    assert section.endswith("</skillx>")


def test_skillx_retrieval_middleware_injects_system_prompt_once(tmp_path, monkeypatch):
    library_path = tmp_path / "extraction_skill_library.json"
    _write_library(library_path)
    monkeypatch.chdir(tmp_path)
    app_config = SimpleNamespace(skillx={"enabled": True, "library_path": str(library_path)})
    middleware = SkillXRetrievalMiddleware(app_config=app_config)
    request = ModelRequest(
        model=object(),
        messages=[HumanMessage(content="Please extract the invoice total", id="turn-1")],
        system_message=SystemMessage(content="Base system prompt."),
        state={"thread_id": "thread-1"},
    )
    captured = []

    result = middleware.wrap_model_call(request, lambda req: captured.append(req) or "ok")
    second_result = middleware.wrap_model_call(request, lambda req: captured.append(req) or "ok")

    assert result == "ok"
    assert second_result == "ok"
    assert len(captured) == 2
    assert captured[0].messages == request.messages
    assert captured[0].system_message is not None
    assert "Base system prompt." in captured[0].system_message.content
    assert "skillx" in captured[0].system_message.content
    assert "extract_invoice_total" in captured[0].system_message.content
    assert captured[1].messages == request.messages
    assert captured[1].system_message == request.system_message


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
    assert captured[0].system_message == request.system_message


def test_skillx_retrieval_middleware_async_uses_native_loader(monkeypatch):
    async def fake_loader(query, app_config, *, model):
        assert query == "draw contour"
        assert app_config.skillx["native_inference"] is True
        assert model is fake_model
        return "<skillx>native selected skills</skillx>"

    fake_model = object()
    monkeypatch.setattr(skillx_middleware_module, "aload_matching_prompt_section", fake_loader)
    app_config = SimpleNamespace(skillx={"enabled": True, "library_path": "library.json", "native_inference": True})
    middleware = SkillXRetrievalMiddleware(app_config=app_config)
    request = ModelRequest(
        model=fake_model,
        messages=[HumanMessage(content="draw contour", id="turn-1")],
        system_message=SystemMessage(content="Base."),
        state={"thread_id": "thread-1"},
    )
    captured = []

    async def handler(req):
        captured.append(req)
        return "ok"

    result = asyncio.run(middleware.awrap_model_call(request, handler))

    assert result == "ok"
    assert captured[0].system_message is not None
    assert "native selected skills" in captured[0].system_message.content
