"""Request-local chat workflow for POST /ask?question=... -> {answer: str}."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
import json
import os
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from src.agent.prompts import SYSTEM_PROMPT
from src.agent.tools import execute_tool, get_tool_schemas


class AgentError(RuntimeError):
    """Map code to an HTTP error in your existing api/chat.py."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["tool_call"]
    name: str = Field(min_length=1, max_length=100)
    arguments: dict


class FinalReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["final"]
    answer: str = Field(min_length=1, max_length=8000)


_REPLY = TypeAdapter(Annotated[ToolRequest | FinalReply, Field(discriminator="type")])


class ChatService:
    def __init__(self, http: httpx.AsyncClient, *, base_url: str,
                 api_key: str = "", timezone_name: str = "Europe/Bratislava",
                 max_calls: int = 5, timeout: float = 60, total_timeout: float = 180,
                 max_prompt_chars: int = 30000):
        if max_calls < 1 or timeout <= 0 or total_timeout <= 0 or max_prompt_chars < 1000:
            raise ValueError("Invalid chat settings")
        self.http = http
        self.url = base_url.rstrip("/") + "/ask"
        self.api_key = api_key
        self.timezone = ZoneInfo(timezone_name)
        self.max_calls, self.timeout = max_calls, timeout
        self.total_timeout, self.max_prompt_chars = total_timeout, max_prompt_chars

    async def _ask(self, messages: list[dict]):
        question = SYSTEM_PROMPT + "\nConversation data:\n" + json.dumps({
            "tools": get_tool_schemas(), "messages": messages,
        }, ensure_ascii=False, allow_nan=False)
        if len(question) > self.max_prompt_chars:
            raise AgentError("context_too_large", "The conversation exceeds the allowed /ask request size")
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            response = await self.http.post(self.url, params={"question": question},
                                            headers=headers, timeout=self.timeout)
            response.raise_for_status()
            if len(response.content) > 1_000_000:
                raise AgentError("invalid_response", "The model response is too large")
            answer = response.json()["answer"]
            if not isinstance(answer, str):
                raise ValueError("answer must be a string")
            answer = answer.strip()
            if answer.startswith("```json\n") and answer.endswith("```"):
                answer = answer[8:-3].strip()
            return _REPLY.validate_json(answer)
        except httpx.TimeoutException:
            raise AgentError("llm_timeout", "The model did not respond within the time limit") from None
        except httpx.HTTPError:
            raise AgentError("llm_unavailable", "Could not reach the model server") from None
        except (ValueError, KeyError, TypeError, ValidationError):
            raise AgentError("invalid_response", "The model response does not follow the JSON protocol") from None

    async def handle_user_message(self, user_message: str, user_context: dict,
                                  flight_data: dict | None) -> dict:
        if not user_message.strip() or len(user_message) > 4000:
            raise ValueError("Message must contain 1..4000 characters")
        messages = [{"role": "context", "data": {
            "current_time": datetime.now(self.timezone).isoformat(),
            "user_context": user_context, "flight_data": flight_data,
        }}, {"role": "user", "content": user_message}]
        results = []
        try:
            async with asyncio.timeout(self.total_timeout):
                for step in range(self.max_calls + 1):
                    reply = await self._ask(messages)
                    if isinstance(reply, FinalReply):
                        return _format_response(reply.answer, results)
                    if step == self.max_calls:
                        break
                    result = await execute_tool(reply.name, reply.arguments, user_context,
                                                flight_data, timeout=self.timeout)
                    results.append(result)
                    messages.extend([
                        {"role": "assistant", "data": reply.model_dump()},
                        {"role": "tool", "name": reply.name, "result": result},
                    ])
                    if step == self.max_calls - 1:
                        messages.append(
                            {"role": "system", "content": "The function call limit has been reached. Return final."})
        except TimeoutError:
            raise AgentError("agent_timeout", "The overall processing time limit has been reached") from None
        return _format_response("The function call limit has been reached. Only retrieved results are available.",
                                results, limit_reached=True)


def _format_response(text: str, results: list[dict], limit_reached: bool = False) -> dict:
    """Preserve existing app envelope; UI values come from functions, not model text."""
    routes = [r for r in results if not r.get("error") and isinstance(r.get("route_segments"), list)]
    active = routes[-1] if routes else None
    sources = list(dict.fromkeys(source for r in results for source in r.get("source_ids", [])
                                 if isinstance(source, str)))
    timings = [r["timing"] for r in results if isinstance(r.get("timing"), dict)]
    timing = timings[-1] if timings else None
    # Unknown is null, not a false assertion of safety.
    red = timing.get("highlight_red") if timing and isinstance(timing.get("highlight_red"), bool) else None
    actions = []
    if active and isinstance(active.get("place_id"), str):
        actions.append({"type": "show_route", "target_place_id": active["place_id"],
                        "route_segments": active["route_segments"]})
    return {"reply_text": text, "sources": sources,
            "ui_flags": {"highlight_time_red": red,
                         "walk_minutes": active.get("walk_minutes") if active else None},
            "actions": actions, "routes": routes,
            "errors": [r["error"] for r in results if r.get("error")],
            "limit_reached": limit_reached}


@asynccontextmanager
async def create_chat_service():
    """Use once in existing FastAPI lifespan; caller must load .env if needed."""
    async with httpx.AsyncClient(trust_env=False) as http:
        yield ChatService(http, base_url=os.environ["LLM_BASE_URL"],
                          api_key=os.getenv("LLM_API_KEY", ""),
                          timezone_name=os.getenv("AIRPORT_TIMEZONE", "Europe/Bratislava"))
