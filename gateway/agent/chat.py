"""ChatAgent: the loop "model asks for a tool -> backend runs it -> model answers".

The reply envelope keeps the format the team agreed on (reply_text, sources, ui_flags,
actions, routes, errors, limit_reached) and adds `flight` for the flight card.
Everything shown in the UI (routes, flight card, sources) comes from tool results,
never from the model's text.
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from gateway.agent.grounding import Grounder
from gateway.agent.llm import AgentError, LLMClient
from gateway.agent.prompts import SYSTEM_PROMPT
from gateway.agent.tools import PassengerContext, ToolRegistry
from gateway.services.info import SourceCatalog

MAX_MESSAGE_CHARS = 2000


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass
class FinalAnswer:
    text: str


class ReplyParser:
    """Small local models drift from the protocol; accept the common variants."""

    @staticmethod
    def parse(raw: str) -> ToolCall | FinalAnswer:
        text = raw.strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            if text:
                return FinalAnswer(text)
            raise ValueError("empty reply")
        data = json.loads(text[start:end + 1])
        if not isinstance(data, dict):
            raise ValueError("reply is not an object")
        kind = data.get("type")
        if kind == "tool_call" or (kind is None and "name" in data and "arguments" in data):
            if not isinstance(data.get("name"), str):
                raise ValueError("tool name missing")
            return ToolCall(data["name"], data.get("arguments") or {})
        for key in ("answer", "response", "text", "message"):
            if isinstance(data.get(key), str) and data[key].strip():
                return FinalAnswer(data[key].strip())
        raise ValueError("unknown reply shape")


class ChatAgent:
    def __init__(self, llm: LLMClient, tools: ToolRegistry, sources: SourceCatalog,
                 clock: Callable[[], datetime], max_tool_calls: int = 4, total_timeout_s: float = 240.0,
                 grounder: Grounder | None = None):
        self.llm, self.tools, self.sources, self.clock = llm, tools, sources, clock
        self.grounder = grounder
        self.max_tool_calls, self.total_timeout_s = max_tool_calls, total_timeout_s
        self.system = SYSTEM_PROMPT + "\nTools:\n" + json.dumps(tools.schemas(), ensure_ascii=False)

    async def handle(self, message: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        message = message.strip()
        if not message or len(message) > MAX_MESSAGE_CHARS:
            raise AgentError("invalid_message", f"Message must contain 1..{MAX_MESSAGE_CHARS} characters")
        passenger = PassengerContext.model_validate(context or {})
        try:
            return await asyncio.wait_for(self._run(message, passenger), self.total_timeout_s)
        except asyncio.TimeoutError:
            raise AgentError("agent_timeout", "The assistant took too long to answer") from None

    async def _prefetch(self, message: str, passenger: PassengerContext):
        """Run the tool calls the question obviously needs, before asking the model."""
        shown: list[tuple[str, dict[str, Any]]] = []
        facts: list[dict[str, Any]] = []
        if self.grounder is None:
            return shown, facts
        flights: dict[str, dict[str, Any]] = {}
        for call in self.grounder.plan(message, passenger):
            arguments = dict(call.arguments)
            if "to_flight_gate" in arguments:
                flight = flights.get(arguments.pop("to_flight_gate").lower())
                target = flight and (flight.get("gate_place_id") or flight.get("belt_place_id"))
                if not target or flight.get("status") == "cancelled":
                    continue
                arguments["to_place_id"] = target
            result = await self.tools.execute(call.name, arguments, passenger)
            if "error" in result:
                continue
            if call.name == "get_flight":
                flights[result["flight"]["flight_id"].lower()] = result["flight"]
                flights[call.arguments["flight_id"].lower()] = result["flight"]
            facts.append({"tool": call.name, "arguments": arguments,
                          "result": self.tools.for_model(call.name, result)})
            if call.show_in_ui:
                shown.append((call.name, result))
        return shown, facts

    async def _run(self, message: str, passenger: PassengerContext) -> dict[str, Any]:
        results, facts = await self._prefetch(message, passenger)
        first: dict[str, Any] = {
            "now": self.clock().isoformat(timespec="minutes"),
            "passenger_context": passenger.model_dump(exclude_none=True),
            "message": message,
        }
        if facts:
            first["known_facts"] = facts
        messages = [{"role": "user", "content": json.dumps(first, ensure_ascii=False)}]
        for step in range(self.max_tool_calls + 1):
            reply = await self._next(messages)
            if isinstance(reply, FinalAnswer):
                return self._envelope(reply.text, results)
            if step == self.max_tool_calls:
                break
            result = await self.tools.execute(reply.name, reply.arguments, passenger)
            results.append((reply.name, result))
            messages += [
                {"role": "assistant", "content": json.dumps({"type": "tool_call", "name": reply.name,
                                                             "arguments": reply.arguments}, ensure_ascii=False)},
                {"role": "user", "content": json.dumps({"tool_result": {
                    "name": reply.name, "result": self.tools.for_model(reply.name, result)}}, ensure_ascii=False)},
            ]
            if step == self.max_tool_calls - 1:
                messages.append({"role": "user", "content": "Tool limit reached. Reply with type final now."})
        return self._envelope("I could not finish the answer; here is what I found.", results, limit_reached=True)

    async def _next(self, messages: list[dict[str, str]]) -> ToolCall | FinalAnswer:
        raw = await self.llm.complete(self.system, messages)
        try:
            return ReplyParser.parse(raw)
        except (ValueError, json.JSONDecodeError):
            retry = messages + [{"role": "assistant", "content": raw[:2000]},
                                {"role": "user", "content": "Reply with exactly one JSON object as specified."}]
            try:
                return ReplyParser.parse(await self.llm.complete(self.system, retry))
            except (ValueError, json.JSONDecodeError):
                raise AgentError("invalid_response", "The model reply does not follow the protocol") from None

    def _envelope(self, text: str, results: list[tuple[str, dict[str, Any]]],
                  limit_reached: bool = False) -> dict[str, Any]:
        ok = [(name, r) for name, r in results if "error" not in r]
        routes = [r for name, r in ok if name == "get_route"]
        flights = [r for name, r in ok if name == "get_flight"]
        flight = flights[-1]["flight"] if flights else None
        timing = flights[-1]["timing"] if flights else None
        actions: list[dict[str, Any]] = []
        if flight:
            actions.append({"type": "show_flight", "flight_id": flight["flight_id"]})
        if routes:
            actions.append({"type": "show_route", "target_place_id": routes[-1]["place_id"]})
        source_ids = [s for _, r in ok for s in r.get("source_ids", [])]
        return {
            "reply_text": text,
            "sources": self.sources.resolve(source_ids),
            "ui_flags": {"highlight_time_red": timing.get("highlight_red") if timing else None,
                         "walk_minutes": None},
            "actions": actions,
            "routes": routes,
            "flight": flight,
            "tools_used": [name for name, _ in results],
            "errors": [r["error"] for _, r in results if "error" in r],
            "demo_data": bool(flight),
            "limit_reached": limit_reached,
            "model": self.llm.name,
        }
