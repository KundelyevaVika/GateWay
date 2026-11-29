"""ChatAgent: the loop "model asks for a tool -> backend runs it -> model answers".

The reply envelope keeps the format the team agreed on (reply_text, sources, ui_flags,
actions, routes, errors, limit_reached) and adds `flight` for the flight card.
Everything shown in the UI (routes, flight card, sources) comes from tool results,
never from the model's text.

Dialogue history lets the model resolve follow-ups ("and by bus?" after a taxi question).
The request shape stays {message, context}, so the agent remembers the last turns itself
(gateway.agent.session); they are placed before the current question, so the model answers
the new question in context. An explicit `history` of [{"role", "text"}] still wins if the
route layer ever forwards one.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from gateway.agent.avia_rules import FlightReminders, detect_language, load_rules
from gateway.agent.grounding import Grounder
from gateway.agent.guard import TopicGuard, Verdict
from gateway.agent.helpdesk import TicketDesk, categories
from gateway.agent.llm import AgentError, LLMClient
from gateway.agent.prompts import SYSTEM_PROMPT
from gateway.agent.session import MAX_HISTORY_CHARS, MAX_HISTORY_TURNS, ConversationMemory, conversation_key
from gateway.agent.tools import CallHelpTool, GetFlightRulesTool, PassengerContext, ToolRegistry
from gateway.services.info import SourceCatalog

MAX_MESSAGE_CHARS = 2000
log = logging.getLogger(__name__)
ANNOUNCED_TTL_S = 30 * 60      # remember announced deadlines for as long as a chat lives
HISTORY_ROLES = {"user": "user", "human": "user", "assistant": "assistant", "bot": "assistant",
                 "model": "assistant", "ai": "assistant"}


def dialogue_history(raw: Any) -> list[dict[str, str]]:
    """Normalise an explicit `history` from a request into chat turns.

    Format: [{"role": "user"|"assistant", "text": "..."}]. `content` is accepted as an alias for
    `text` and unknown roles are dropped, so a client that drifts from the format cannot break
    the chat.
    """
    if not isinstance(raw, (list, tuple)):
        return []
    turns: list[dict[str, str]] = []
    for item in raw[-MAX_HISTORY_TURNS:]:
        if not isinstance(item, dict):
            continue
        role = HISTORY_ROLES.get(str(item.get("role", "")).strip().lower())
        text = item.get("text") if isinstance(item.get("text"), str) else item.get("content")
        text = text.strip()[:MAX_HISTORY_CHARS] if isinstance(text, str) else ""
        if role and text:
            turns.append({"role": role, "text": text})
    return turns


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


def _attach_rule_book(tools: ToolRegistry, clock: Callable[[], datetime]) -> bool:
    """Register get_flight_rules from the tools already present, so container.py stays untouched.

    The airline rule book is part of the agent, not of the server wiring: it only needs the
    flight service (the tool next to it) and, optionally, the places index for counters.
    """
    if "get_flight_rules" in tools:
        return True
    if load_rules() is None:
        return False
    get_flight = tools.get("get_flight")
    if get_flight is None:
        return False
    places = getattr(tools.get("find_places"), "places", None)
    tools.register(GetFlightRulesTool(get_flight.flights, places, clock))
    return True


def _attach_help_desk(tools: ToolRegistry, clock: Callable[[], datetime]) -> "TicketDesk | None":
    """Register call_help with a fresh ticket desk, so container.py stays untouched.

    The desk needs only the clock, which the agent already has, so the chat can open an
    emergency ticket without the server wiring knowing about it.
    """
    if "call_help" in tools:
        return getattr(tools.get("call_help"), "desk", None)
    desk = TicketDesk(clock)
    tools.register(CallHelpTool(desk))
    return desk


class AnnouncementLedger:
    """Deadlines already stated in a conversation, so the chat does not repeat itself.

    The reminder is worth saying once ("check-in closes in 3 minutes"). Saying it again in every
    later answer would bury the actual reply, so each (flight, event, time) is announced once.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic, ttl_s: float = ANNOUNCED_TTL_S):
        self.clock, self.ttl_s = clock, ttl_s
        self._said: dict[str, dict[str, float]] = {}

    @staticmethod
    def key_of(reminders: dict[str, Any]) -> list[str]:
        """Identity of each deadline that was stated: flight + event + time."""
        # The tool plan calls the list "reminders"; the envelope block calls it "notifications".
        stated = reminders.get("notifications")
        if stated is None:
            stated = FlightReminders.notifications(reminders)
        return [f"{reminders['flight_id']}|{item['event']}|{item['at']}" for item in stated]

    def fresh(self, conversation: str, reminders: dict[str, Any] | None) -> dict[str, Any] | None:
        """The same plan with the already-announced deadlines dropped from `notifications`."""
        if not reminders:
            return None
        self._prune(conversation)
        said = self._said.get(conversation, {})
        keys = self.key_of(reminders)
        if not any(key not in said for key in keys):
            return {**reminders, "reminders": [], "notifications": []}
        return reminders

    def mark(self, conversation: str, reminders: dict[str, Any] | None) -> None:
        if not reminders:
            return
        said = self._said.setdefault(conversation, {})
        now = self.clock()
        for key in self.key_of(reminders):
            said.setdefault(key, now)

    def _prune(self, conversation: str) -> None:
        said = self._said.get(conversation)
        if not said:
            return
        cutoff = self.clock() - self.ttl_s
        fresh = {key: seen for key, seen in said.items() if seen >= cutoff}
        if fresh:
            self._said[conversation] = fresh
        else:
            self._said.pop(conversation, None)


class ChatAgent:
    def __init__(self, llm: LLMClient, tools: ToolRegistry, sources: SourceCatalog,
                 clock: Callable[[], datetime], max_tool_calls: int = 4, total_timeout_s: float = 240.0,
                 grounder: Grounder | None = None, memory: ConversationMemory | None = None,
                 announcements: AnnouncementLedger | None = None,
                 guard: TopicGuard | None = None):
        self.llm, self.tools, self.sources, self.clock = llm, tools, sources, clock
        self.has_rule_book = _attach_rule_book(tools, clock)
        self.help_desk = _attach_help_desk(tools, clock)
        self.has_help_desk = self.help_desk is not None
        self.announcements = announcements if announcements is not None else AnnouncementLedger()
        self.grounder = grounder
        # Off-topic messages are refused locally, before the model is asked, so they cost nothing.
        self.guard = guard if guard is not None else TopicGuard()
        self.memory = memory if memory is not None else ConversationMemory()
        self.max_tool_calls, self.total_timeout_s = max_tool_calls, total_timeout_s
        self.system = SYSTEM_PROMPT + "\nTools:\n" + json.dumps(tools.schemas(), ensure_ascii=False)

    async def handle(self, message: str, context: dict[str, Any] | None = None,
                     history: Any = None) -> dict[str, Any]:
        message = message.strip()
        if not message or len(message) > MAX_MESSAGE_CHARS:
            raise AgentError("invalid_message", f"Message must contain 1..{MAX_MESSAGE_CHARS} characters")
        passenger = PassengerContext.model_validate(context or {})
        key = conversation_key(context)
        explicit = dialogue_history(history)
        turns = explicit or self.memory.turns(key)
        escalated: list[Any] = []
        if self.help_desk is not None:
            # The browser does not send a chat id, so the agent binds the ticket to its own key.
            passenger = passenger.model_copy(update={"conversation": key})
            # A call for help that got no answer is an emergency on its own, and the only moment
            # the agent runs is an incoming message: the sweep lives here. The next writer may be
            # a different passenger, so the owner is told on their own next turn.
            self.help_desk.sweep()
            escalated = self.help_desk.unannounced_escalations(key)
            self.help_desk.touch(key)          # this message proves the passenger is still there
        verdict = self.guard.check(message, passenger, turns)
        if not verdict.allowed:
            # Refused here, not by the model: an off-topic message must not spend a token.
            # A pending escalation still outranks the refusal: a passenger in trouble must be
            # told that help is on the way even while asking something unrelated.
            help_block = self._help_block([], escalated, key) if escalated else None
            envelope = self._refused(verdict, help_block)
            if help_block and self.help_desk is not None:
                self.help_desk.mark_announced(escalated)
            if not explicit:
                self.memory.remember(key, message, envelope["reply_text"])
            return envelope
        try:
            envelope = await asyncio.wait_for(self._run(message, passenger, turns, key, escalated),
                                              self.total_timeout_s)
        except asyncio.TimeoutError:
            raise AgentError("agent_timeout", "The assistant took too long to answer") from None
        except AgentError:
            raise
        except Exception:  # noqa: BLE001 - the API maps AgentError, anything else is a bare 500
            log.exception("Chat agent failed")
            raise AgentError("agent_failed", "The assistant could not answer this message") from None
        self.announcements.mark(key, envelope.get("reminders"))
        if self.help_desk is not None and escalated:
            # One escalation per passenger: saying "you stopped answering" again and again
            # would be noise, and the ticket stays escalated regardless.
            self.help_desk.mark_announced(escalated)
        if not explicit:
            # Only the agent's own memory is updated, so a client cannot rewrite the history.
            self.memory.remember(key, message, envelope["reply_text"])
        return envelope

    def _refused(self, verdict: Verdict,
                 help_block: dict[str, Any] | None = None) -> dict[str, Any]:
        """Envelope for a message the guard refused: no tools, no sources, no model.

        The shape matches `_envelope` exactly, so the team's routes and the UI need no change;
        the extra `off_topic` field is additive, like `reminders` and `help`, and the refusal is
        already inside `reply_text` because the chat renders that and nothing else.
        """
        return {
            "reply_text": self._with_help(verdict.reply, help_block),
            "sources": [],
            "ui_flags": {"highlight_time_red": None, "walk_minutes": None},
            "actions": [],
            "routes": [],
            "flight": None,
            "flights": [],
            "tools_used": [],
            "errors": [],
            "demo_data": False,
            "limit_reached": False,
            "model": self.llm.name,
            "reminders": None,
            "help": help_block,
            "off_topic": verdict.as_dict(),
        }

    async def _prefetch(self, message: str, passenger: PassengerContext,
                        history: list[dict[str, str]] | None = None):
        """Run the tool calls the question obviously needs, before asking the model."""
        shown: list[tuple[str, dict[str, Any]]] = []
        facts: list[dict[str, Any]] = []
        flights: dict[str, dict[str, Any]] = {}
        planned_rules: dict[str, Any] | None = None
        help_calls: list[dict[str, Any]] = []
        language = detect_language(message)
        if self.grounder is not None:
            for call in self.grounder.plan(message, passenger, history):
                arguments = dict(call.arguments)
                if call.name == "get_flight_rules" and "language" not in arguments:
                    # The reminder text must be in the passenger's language, not the tool default.
                    arguments["language"] = language
                if call.name == "call_help" and "language" not in arguments:
                    arguments["language"] = language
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
                if call.name == "get_flight_rules":
                    planned_rules = result
                if call.name == "call_help":
                    help_calls.append({"arguments": arguments, "result": result})
                facts.append({"tool": call.name, "arguments": arguments,
                              "result": self.tools.for_model(call.name, result)})
                if call.show_in_ui:
                    shown.append((call.name, result))
        reminders = await self._reminders(passenger, flights, facts, planned_rules, language)
        return shown, facts, reminders, help_calls

    async def _reminders(self, passenger: PassengerContext, flights: dict[str, dict[str, Any]],
                         facts: list[dict[str, Any]], known: dict[str, Any] | None = None,
                         language: str = "ru") -> dict[str, Any] | None:
        """Airline deadlines for the flight in play, fetched without being asked.

        The rule book (data/avia_rules.json) says when check-in, bag drop and boarding close;
        those deadlines are worth stating before the passenger asks. The result is fed to the
        model and, when a deadline is close, announced in the reply itself.
        """
        if "get_flight_rules" not in self.tools:
            return None
        plan = dict(known) if known else None
        ids = list(dict.fromkeys(f["flight_id"] for f in flights.values()))
        if not ids and passenger.flight_id:
            ids = [passenger.flight_id]
        if plan:
            # The grounder already fetched this flight's rules; do not fetch them twice.
            ids = [i for i in ids if i.lower() != plan["flight_id"].lower()]
        for flight_id in ids[:2]:
            arguments = {"flight_id": flight_id, "language": language}
            result = await self.tools.execute("get_flight_rules", arguments, passenger)
            if "error" in result:
                continue
            facts.append({"tool": "get_flight_rules", "arguments": arguments,
                          "result": self.tools.for_model("get_flight_rules", result)})
            plan = result
        return plan

    async def _run(self, message: str, passenger: PassengerContext,
                   history: list[dict[str, str]] | None = None,
                   conversation: str = "", escalated: list[Any] | None = None) -> dict[str, Any]:
        history = history or []
        escalated = escalated or []
        results, facts, reminders, help_calls = await self._prefetch(message, passenger, history)
        # A deadline announced in an earlier turn is not repeated in this one.
        reminders = self.announcements.fresh(conversation, reminders)
        first: dict[str, Any] = {
            "now": self.clock().isoformat(timespec="minutes"),
            "passenger_context": passenger.model_dump(exclude_none=True),
            "message": message,
        }
        if facts:
            first["known_facts"] = facts
        if history:
            first["conversation_so_far"] = "the turns before this message; use them for follow-ups"
        messages = [{"role": turn["role"], "content": turn["text"]} for turn in history]
        messages.append({"role": "user", "content": json.dumps(first, ensure_ascii=False)})
        for step in range(self.max_tool_calls + 1):
            reply = await self._next(messages)
            if isinstance(reply, FinalAnswer):
                return self._envelope(reply.text, results, reminders=reminders,
                                      help_calls=help_calls, escalated=escalated,
                                      conversation=conversation)
            if step == self.max_tool_calls:
                break
            # A small model sometimes sends a list or a string instead of an object. Passing that
            # to dict() would crash the whole chat with a bare 500; an empty object instead lets
            # the tool layer answer "invalid_arguments", which the model can recover from.
            arguments = dict(reply.arguments) if isinstance(reply.arguments, dict) else {}
            if reply.name == "call_help" and "language" not in arguments:
                # The model rarely passes the language; the passenger's own words already show it.
                arguments["language"] = detect_language(message)
            result = await self.tools.execute(reply.name, arguments, passenger)
            results.append((reply.name, result))
            if reply.name == "call_help" and "error" not in result:
                help_calls.append({"arguments": arguments, "result": result})
            messages += [
                {"role": "assistant", "content": json.dumps({"type": "tool_call", "name": reply.name,
                                                             "arguments": arguments}, ensure_ascii=False)},
                {"role": "user", "content": json.dumps({"tool_result": {
                    "name": reply.name, "result": self.tools.for_model(reply.name, result)}}, ensure_ascii=False)},
            ]
            if step == self.max_tool_calls - 1:
                messages.append({"role": "user", "content": "Tool limit reached. Reply with type final now."})
        return self._envelope("I could not finish the answer; here is what I found.", results,
                              reminders=reminders, limit_reached=True, help_calls=help_calls,
                              escalated=escalated, conversation=conversation)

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
                  reminders: dict[str, Any] | None = None,
                  limit_reached: bool = False,
                  help_calls: list[dict[str, Any]] | None = None,
                  escalated: list[Any] | None = None,
                  conversation: str = "") -> dict[str, Any]:
        ok = [(name, r) for name, r in results if "error" not in r]
        routes = [r for name, r in ok if name == "get_route"]
        flights = [r for name, r in ok if name == "get_flight"]
        boards = [r for name, r in ok if name == "search_flights"]
        flight = flights[-1]["flight"] if flights else None
        timing = flights[-1]["timing"] if flights else None
        # The UI may render a short board from a search_flights answer; the field is additive.
        board = boards[-1] if boards else None
        actions: list[dict[str, Any]] = []
        if flight:
            actions.append({"type": "show_flight", "flight_id": flight["flight_id"]})
        if routes:
            actions.append({"type": "show_route", "target_place_id": routes[-1]["place_id"]})
        source_ids = [s for _, r in ok for s in r.get("source_ids", [])]
        if reminders:
            source_ids += reminders["source_ids"]
        help_block = self._help_block(help_calls, escalated, conversation)
        return {
            "reply_text": self._with_banner(self._with_help(text, help_block), reminders),
            "sources": self._resolve_sources(source_ids, reminders),
            "ui_flags": {"highlight_time_red": timing.get("highlight_red") if timing else None,
                         "walk_minutes": None},
            "actions": actions,
            "routes": routes,
            "flight": flight,
            "flights": board["flights"] if board else [],
            "tools_used": [name for name, _ in results],
            "errors": [r["error"] for _, r in results if "error" in r],
            "demo_data": bool(flight or board),
            "limit_reached": limit_reached,
            "model": self.llm.name,
            # Additive: published airline deadlines for the flight in play.
            "reminders": self._reminder_block(reminders),
            # Additive: an emergency ticket opened (or escalated) for this passenger.
            "help": help_block,
            # Additive: the guard's verdict, so the UI can style a refused message differently.
            "off_topic": None,
        }

    @staticmethod
    def _reminder_block(reminders: dict[str, Any] | None) -> dict[str, Any] | None:
        if not reminders:
            return None
        return {
            "flight_id": reminders["flight_id"],
            "airline": reminders["airline"],
            "airline_in_rule_book": reminders["airline_in_rule_book"],
            "scheduled": reminders["scheduled"],
            "delay_minutes": reminders["delay_minutes"],
            "announcement": FlightReminders.banner(reminders),
            "notifications": FlightReminders.notifications(reminders),
            "summary": FlightReminders.summary_lines(reminders),
            "deadlines": reminders["deadlines"],
            "not_announced": [{"event": item["event"], "state": item["state"],
                               "reason": item["reason"]} for item in reminders["unresolved"]],
            "notes": reminders["notes"],
            "rules_checked_on": reminders["rules_checked_on"],
            "rules_review_due_on": reminders["rules_review_due_on"],
        }

    def _resolve_sources(self, source_ids: list[str],
                         reminders: dict[str, Any] | None) -> list[dict[str, Any]]:
        """Resolve ids through the app catalogue, then fill airline rules from the rule book.

        SourceCatalog only knows the map, OpenSky and the airport FAQ; airline rule sources
        come from data/avia_rules.json and would otherwise render as a bare id.
        """
        resolved = self.sources.resolve(source_ids)
        extra = {s["id"]: {"id": s["id"], "title": s["title"], "url": s.get("url"),
                           "checked": s.get("checked_on")}
                 for s in (reminders or {}).get("sources", [])}
        return [extra.get(item["id"], item) if item["url"] is None else item for item in resolved]

    @staticmethod
    def _help_block(help_calls: list[dict[str, Any]] | None,
                    escalated: list[Any] | None = None,
                    conversation: str = "") -> dict[str, Any] | None:
        """The ticket(s) touched in this turn, plus the button set the chat can offer.

        `escalated` is the whole process's sweep, so it is filtered to this conversation: a
        neighbour's silent ticket must not appear in this passenger's chat.
        """
        tickets = [c["result"]["ticket"] for c in (help_calls or []) if "ticket" in c["result"]]
        escalated_tickets = [t.to_dict() for t in (escalated or [])
                             if not conversation or t.conversation == conversation]
        if not tickets and not escalated_tickets:
            return None
        return {"tickets": tickets or escalated_tickets, "escalated": escalated_tickets,
                "categories": categories(), "open": True}

    @staticmethod
    def _with_help(text: str, help_block: dict[str, Any] | None) -> str:
        """Put the ticket confirmation in front of the reply.

        The chat UI renders reply_text only, so a ticket that lives in the `help` field would
        never be seen. The model is told to quote it; when it did not, the server does — a
        passenger who called for help must always see that help was actually requested.
        """
        if not help_block:
            return text
        spoken = (text or "").lower()
        lines: list[str] = []
        for ticket in help_block["tickets"]:
            message = ticket["message"]
            if ticket["id"].lower() in spoken or message.lower() in spoken:
                continue                      # the reply already says it
            lines.append(message)
        if not lines:
            return text
        confirmation = "\n\n".join(lines)
        return f"{confirmation}\n\n{text}" if text else confirmation

    @staticmethod
    def _with_banner(text: str, reminders: dict[str, Any] | None) -> str:
        """Put a deadline that is due right now in front of the reply.

        The chat UI renders reply_text only, so a deadline that lives in the `reminders` field
        would never be seen. The prompt asks the model to state it; when the model did not, the
        server does, so "check-in closes in 15 minutes" cannot be lost.
        """
        if not reminders:
            return text
        spoken = text.lower()
        # Drop only the times the reply already states: a reply that mentions one deadline must
        # still announce the other, and a deadline is never repeated twice in one bubble.
        already = [item["at"] for item in FlightReminders.notifications(reminders)
                   if item["at"] in spoken]
        banner = FlightReminders.banner(reminders, exclude_at=already)
        if not banner:
            return text
        return f"{banner}\n\n{text}" if text else banner
