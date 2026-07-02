from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from hashlib import sha1
from typing import TYPE_CHECKING, override

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ModelCallResult, ModelRequest, ModelResponse
from langchain_core.messages import HumanMessage, SystemMessage

from deerflow.skillx.library import aload_matching_prompt_section, load_matching_prompt_section_with_model
from deerflow.utils.messages import get_original_user_content_text

if TYPE_CHECKING:
    from deerflow.config.app_config import AppConfig

logger = logging.getLogger(__name__)

class SkillXRetrievalMiddleware(AgentMiddleware):
    """Inject relevant SkillX library entries for the current user turn."""

    def __init__(self, *, app_config: AppConfig | None = None) -> None:
        super().__init__()
        self._app_config = app_config
        self._injected_turns: set[tuple[str, str]] = set()

    @staticmethod
    def _latest_user_query(messages: list) -> tuple[str, str]:
        for index, message in reversed(list(enumerate(messages))):
            if not isinstance(message, HumanMessage):
                continue
            if message.additional_kwargs.get("hide_from_ui"):
                continue
            text = get_original_user_content_text(message.content, message.additional_kwargs)
            if text.strip():
                message_id = getattr(message, "id", None) or f"{index}:{sha1(text.encode('utf-8')).hexdigest()}"
                return text, str(message_id)
        return "", ""

    @staticmethod
    def _thread_id(request: ModelRequest) -> str:
        runtime = getattr(request, "runtime", None)
        context = getattr(runtime, "context", None)
        if isinstance(context, dict):
            thread_id = context.get("thread_id") or context.get("conversation_id")
            if thread_id:
                return str(thread_id)
        state = getattr(request, "state", None)
        if isinstance(state, dict):
            thread_id = state.get("thread_id") or state.get("conversation_id")
            if thread_id:
                return str(thread_id)
        return "default"

    @staticmethod
    def _with_skillx_system_message(request: ModelRequest, section: str) -> ModelRequest:
        existing = request.system_message
        if existing is None:
            return request.override(system_message=SystemMessage(content=section))

        content = existing.content
        if isinstance(content, str):
            if "<skillx>" in content or "<skillx_context>" in content:
                return request
            new_content = f"{content.rstrip()}\n\n{section}" if content.strip() else section
        elif isinstance(content, list):
            if any(isinstance(item, str) and ("<skillx>" in item or "<skillx_context>" in item) for item in content):
                return request
            new_content = [*content, {"type": "text", "text": section}]
        else:
            new_content = f"{content}\n\n{section}"

        return request.override(
            system_message=SystemMessage(
                content=new_content,
                additional_kwargs=existing.additional_kwargs,
                response_metadata=existing.response_metadata,
                name=existing.name,
                id=existing.id,
            )
        )

    def _augment_request(self, request: ModelRequest) -> ModelRequest:
        query, turn_id = self._latest_user_query(list(request.messages))
        if not query:
            return request
        cache_key = (self._thread_id(request), turn_id)
        if cache_key in self._injected_turns:
            return request
        try:
            section = load_matching_prompt_section_with_model(query, self._app_config, model=request.model)
        except Exception:
            logger.exception("SkillX retrieval failed; continuing without SkillX context")
            return request
        if not section:
            return request
        augmented = self._with_skillx_system_message(request, section)
        if augmented is not request:
            self._injected_turns.add(cache_key)
        return augmented

    async def _augment_request_async(self, request: ModelRequest) -> ModelRequest:
        query, turn_id = self._latest_user_query(list(request.messages))
        if not query:
            return request
        cache_key = (self._thread_id(request), turn_id)
        if cache_key in self._injected_turns:
            return request
        try:
            section = await aload_matching_prompt_section(query, self._app_config, model=request.model)
        except Exception:
            logger.exception("SkillX retrieval failed; continuing without SkillX context")
            return request
        if not section:
            return request
        augmented = self._with_skillx_system_message(request, section)
        if augmented is not request:
            self._injected_turns.add(cache_key)
        return augmented

    @override
    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelCallResult:
        return handler(self._augment_request(request))

    @override
    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelCallResult:
        return await handler(await self._augment_request_async(request))
