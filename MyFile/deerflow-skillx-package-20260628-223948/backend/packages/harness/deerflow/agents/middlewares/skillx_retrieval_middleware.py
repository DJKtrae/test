from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, override

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ModelCallResult, ModelRequest, ModelResponse
from langchain_core.messages import HumanMessage

from deerflow.skillx.library import load_matching_prompt_section
from deerflow.utils.messages import get_original_user_content_text

if TYPE_CHECKING:
    from deerflow.config.app_config import AppConfig

logger = logging.getLogger(__name__)

_SKILLX_CONTEXT_KEY = "skillx_context"


class SkillXRetrievalMiddleware(AgentMiddleware):
    """Inject relevant SkillX library entries for the current user turn."""

    def __init__(self, *, app_config: AppConfig | None = None) -> None:
        super().__init__()
        self._app_config = app_config

    @staticmethod
    def _latest_user_query(messages: list) -> str:
        for message in reversed(messages):
            if not isinstance(message, HumanMessage):
                continue
            if message.additional_kwargs.get("hide_from_ui"):
                continue
            text = get_original_user_content_text(message.content, message.additional_kwargs)
            if text.strip():
                return text
        return ""

    def _augment_request(self, request: ModelRequest) -> ModelRequest:
        query = self._latest_user_query(list(request.messages))
        if not query:
            return request
        try:
            section = load_matching_prompt_section(query, self._app_config)
        except Exception:
            logger.exception("SkillX retrieval failed; continuing without SkillX context")
            return request
        if not section:
            return request
        context_message = HumanMessage(
            content=section,
            name="skillx_context",
            additional_kwargs={"hide_from_ui": True, _SKILLX_CONTEXT_KEY: True},
        )
        return request.override(messages=[*request.messages, context_message])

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
        return await handler(self._augment_request(request))
