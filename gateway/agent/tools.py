"""Tools the model may call. Each tool is a thin adapter over a service, so the
assistant and the app's own screens always show the same data."""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Callable, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model, field_validator

from gateway.agent.avia_rules import EVENT_FAMILIES, EVENT_LABEL, EVENTS, FlightReminders, detect_language, load_rules
from gateway.agent.helpdesk import CATEGORIES, TicketDesk, categories, detect_request
from gateway.services import FlightService, InfoService, PlaceService, RouteNotFound, RoutePlanner, RouteRequest
from gateway.services.info import OPENSKY_SOURCE
from gateway.services.places import CATEGORY_ALIASES

log = logging.getLogger(__name__)
# A ticket note is the passenger's own words, so it may be as long as the chat message itself.
MAX_NOTE_CHARS = 2000
PlaceCategory = Literal[tuple(CATEGORY_ALIASES)]  # type: ignore[valid-type]
RuleEvent = Literal[(*EVENTS, "boarding_opens", *EVENT_FAMILIES)]  # type: ignore[valid-type]
HelpCategory = Literal[tuple(CATEGORIES)]  # type: ignore[valid-type]


class PassengerContext(BaseModel):
    """What the app knows about the passenger. Sent with every chat message."""
    model_config = ConfigDict(extra="ignore")
    flight_id: Optional[str] = None
    location_place_id: Optional[str] = None
    floor_id: Optional[str] = None
    x: Optional[float] = None
    y: Optional[float] = None
    needs: list[str] = Field(default_factory=list)   # e.g. ["wheelchair"]
    # Set by the agent from the request, not by the browser: which chat a ticket belongs to.
    conversation: Optional[str] = None

    @property
    def wheelchair(self) -> bool:
        return "wheelchair" in self.needs


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


def error(code: str, message: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": message}}


class Tool(ABC):
    name: str
    description: str
    Args: type[Arguments]

    @abstractmethod
    def run(self, args: Arguments, context: PassengerContext) -> dict[str, Any]:
        """Return a JSON-serialisable dict; use error() for expected failures."""

    def for_model(self, result: dict[str, Any]) -> dict[str, Any]:
        """Compact view sent back to the model (the full result goes to the app)."""
        return result

    def schema(self) -> dict[str, Any]:
        return {"name": self.name, "description": self.description,
                "parameters": self.Args.model_json_schema()}


# ---------------------------------------------------------------------------- tools
class GetFlightTool(Tool):
    name = "get_flight"
    description = ("Flight status, gate or baggage belt, delay and boarding timing. "
                   "Omit flight_id to use the passenger's selected flight.")

    class Args(Arguments):
        flight_id: Optional[str] = Field(default=None, max_length=20)

    def __init__(self, flights: FlightService):
        self.flights = flights

    def run(self, args, context):
        flight_id = args.flight_id or context.flight_id
        if not flight_id:
            return error("no_flight", "No flight number given and none selected in the app")
        flight = self.flights.get(flight_id)
        if flight is None:
            return error("flight_not_found", f"Flight {flight_id} is not on today's board")
        return {"flight": self.flights.card(flight), "source_ids": [OPENSKY_SOURCE.id],
                "timing": self.flights.timing(flight)}

    def for_model(self, result):
        if "error" in result:
            return result
        f, t = result["flight"], result["timing"]
        hhmm = lambda iso: iso[11:16] if iso else None  # noqa: E731
        return {"flight_id": f["flight_id"], "type": f["type"], "airline": f["airline"],
                "from": f["origin"], "to": f["destination"], "status": f["status"],
                "scheduled": hhmm(f["scheduled"]), "expected": hhmm(f["expected"]),
                "delay_minutes": f["delay_minutes"], "gate": f["gate"], "baggage_belt": f["belt"],
                "boarding": f"{hhmm(f['boarding_start'])}-{hhmm(f['boarding_end'])}" if f["boarding_start"] else None,
                "boarding_state": t["boarding_state"], "minutes_to_boarding_end": t["minutes_to_boarding_end"],
                "demo_fields": f["simulated_fields"]}


class SearchFlightsTool(Tool):
    name = "search_flights"
    description = ("Search today's flight board. Use English names: country 'France', city 'Paris'. "
                   "type is 'departure' or 'arrival'. Returns at most 10 flights, upcoming first.")

    class Args(Arguments):
        country: Optional[str] = Field(default=None, max_length=60)
        city: Optional[str] = Field(default=None, max_length=60)
        airline: Optional[str] = Field(default=None, max_length=60)
        type: Optional[Literal["departure", "arrival"]] = None
        status: Optional[str] = Field(default=None, max_length=20)

    def __init__(self, flights: FlightService):
        self.flights = flights

    def run(self, args, context):
        found = self.flights.search(type=args.type, status=args.status, airline=args.airline,
                                    city=args.city, country=args.country)
        upcoming = [f for f in found if f.status not in ("departed", "landed")]
        shown = (upcoming or found)[:10]
        return {
            "count": len(found), "upcoming_count": len(upcoming),
            "flights": [{"flight_id": f.flight_id, "type": f.type, "airline": f.airline,
                         "from": f.origin, "to": f.destination, "scheduled": f.scheduled.strftime("%H:%M"),
                         "expected": f.expected.strftime("%H:%M"), "status": f.status, "gate": f.gate}
                        for f in shown],
            "source_ids": [OPENSKY_SOURCE.id],
        }


class FindPlacesTool(Tool):
    name = "find_places"
    description = ("Find places in the terminal by category and/or name: floor, opening hours, status, "
                   "whether a route can be drawn, and official notes.")

    class Args(Arguments):
        category: Optional[PlaceCategory] = None
        query: Optional[str] = Field(default=None, max_length=60)

    def __init__(self, places: PlaceService, info: InfoService, map_source_id: str):
        self.places, self.info, self.map_source_id = places, info, map_source_id

    def run(self, args, context):
        if not args.category and not args.query:
            return error("invalid_arguments", "Give a category or a query")
        found = self.places.search(category=args.category, query=args.query)[:8]
        topics = {p.official_info_topic for p in found if p.official_info_topic}
        if args.category:
            topics |= {t.id for t in self.info.search(args.category)[:1]}
        official = [self.info.get(t) for t in topics if self.info.get(t)]
        return {
            "places": [{"id": p.id, "name": p.name, "category": p.category, "floor_id": p.floor_id,
                        "opening_hours": p.opening_hours, "status": p.operational_status,
                        "routable": self.places.is_routable(p), "notes": list(p.notes)} for p in found],
            "official_info": [t.to_dict() for t in official],
            "source_ids": [self.map_source_id] + [s for t in official for s in t.source_ids],
        }


class GetRouteTool(Tool):
    name = "get_route"
    description = ("Walking route from the passenger's current location to a place id, or to the nearest "
                   "place of a category. Returns floors and steps; no walking time exists.")

    class Args(Arguments):
        to_place_id: Optional[str] = Field(default=None, max_length=100)
        category: Optional[PlaceCategory] = None
        accessible: Optional[bool] = None

    def __init__(self, planner: RoutePlanner, map_source_id: str):
        self.planner, self.map_source_id = planner, map_source_id

    def run(self, args, context):
        if not (context.location_place_id or (context.floor_id and context.x is not None)):
            return error("unknown_location", "The passenger's location is unknown: ask them to pick it in the app")
        request = RouteRequest(
            to_place_id=args.to_place_id, to_category=args.category,
            from_place_id=context.location_place_id, floor_id=context.floor_id, x=context.x, y=context.y,
            accessible=context.wheelchair if args.accessible is None else args.accessible,
        )
        try:
            route = self.planner.plan(request).to_dict()
        except (RouteNotFound, ValueError, KeyError) as exc:
            return error("route_not_found", str(exc).strip("'\""))
        route["source_ids"] = [self.map_source_id]
        return route

    def for_model(self, result):
        if "error" in result:
            return result
        return {"destination": result["destination"]["name"], "floor_id": result["destination"]["floor_id"],
                "steps": [leg["instruction"] for leg in result["legs"]], "walk_minutes": None,
                "warnings": result["warnings"], "shown_on_map": True}


class GetInfoTool(Tool):
    name = "get_info"
    description = ("Official practical information: liquids, security, left_luggage, pharmacy, money, "
                   "reduced_mobility, flight_cancelled, flight_delayed, transport_city, airport_hours.")

    def __init__(self, info: InfoService):
        self.info = info
        self.Args = create_model("GetInfoArgs", __base__=Arguments,
                                 topic=(Literal[tuple(info.ids())], ...))  # type: ignore[valid-type]

    def run(self, args, context):
        topic = self.info.get(args.topic)
        return {"topic": topic.to_dict(), "source_ids": list(topic.source_ids)}


class GetFlightRulesTool(Tool):
    name = "get_flight_rules"
    description = (
        "Published airline deadlines for the passenger's departure: when online check-in, airport "
        "check-in, bag drop, gate arrival and boarding close, each with the place the passenger has "
        "to go to. Deadlines count from the scheduled departure and come from the airline rule book, "
        "not from live airport status. Omit flight_id to use the passenger's selected flight.")

    class Args(Arguments):
        flight_id: Optional[str] = Field(default=None, max_length=20)
        event: Optional[RuleEvent] = None
        language: Optional[Literal["ru", "en", "sk"]] = None

    def __init__(self, flights: FlightService, places: Optional[PlaceService] = None,
                 clock: Callable[[], Any] | None = None, language: str = "ru"):
        self.flights, self.clock, self.language = flights, clock, language
        rules = load_rules()
        self.reminders = FlightReminders(rules, places) if rules is not None else None

    def run(self, args, context):
        if self.reminders is None:
            return error("rules_unavailable", "The airline rule book is not installed on this server")
        flight_id = args.flight_id or context.flight_id
        if not flight_id:
            return error("no_flight", "No flight number given and none selected in the app")
        flight = self.flights.get(flight_id)
        if flight is None:
            return error("flight_not_found", f"Flight {flight_id} is not on today's board")
        language = args.language or self.language
        plan = self.reminders.plan(flight, self._now(), language, event=args.event)
        plan["summary"] = FlightReminders.summary_lines(plan)
        plan["announcement"] = FlightReminders.banner(plan)
        return plan

    def _now(self):
        now = self.clock() if self.clock else None
        if now is None:
            from datetime import datetime
            from zoneinfo import ZoneInfo
            now = datetime.now(ZoneInfo("Europe/Bratislava"))
        return now

    def for_model(self, result):
        if "error" in result:
            return result
        language = result.get("language", "ru")
        return {
            "flight_id": result["flight_id"], "airline": result["airline"],
            "airline_in_rule_book": result["airline_in_rule_book"],
            "scheduled": result["scheduled"], "delay_minutes": result["delay_minutes"],
            "deadlines": [{"at": item["at"], "event": item["event"],
                           "label": EVENT_LABEL.get(item["event"], {}).get(language, item["event"]),
                           "minutes_left": item["minutes_left"], "state": item["state"],
                           "message": item["message"], "rule_id": item["rule_id"],
                           "confidence": item["confidence"], "basis": item["basis"]}
                          for item in result["deadlines"]],
            "not_announced": [{"event": item["event"], "state": item["state"], "reason": item["reason"]}
                              for item in result["unresolved"]],
            "notes": result["notes"], "rules_checked_on": result["rules_checked_on"],
            "rules_review_due_on": result["rules_review_due_on"],
        }


class CallHelpTool(Tool):
    name = "call_help"
    description = (
        "Call airport staff to the passenger RIGHT NOW and open an emergency ticket. Use it as soon "
        "as the passenger asks for help in words (\"help me\", \"pomôžte mi\", \"sos\", "
        "\"call help\"), reports feeling unwell, needs a wheelchair, is lost, or a child is missing "
        "or alone. Categories: wheelchair, medical, lost, child, other. The result contains the "
        "ticket number and the exact confirmation to show the passenger — never invent a ticket.")

    class Args(Arguments):
        category: HelpCategory
        note: Optional[str] = Field(default=None, max_length=MAX_NOTE_CHARS)
        language: Optional[Literal["ru", "en", "sk"]] = None

        @field_validator("note", mode="before")
        @classmethod
        def _shorten(cls, value):
            # A passenger who describes the whole problem ("я потерялся, я в розовом пальто, у
            # выхода 3…") must still get a ticket: the note is cut, never rejected.
            if isinstance(value, str) and len(value) > MAX_NOTE_CHARS:
                return value[:MAX_NOTE_CHARS]
            return value

    def __init__(self, desk: TicketDesk, language: str = "ru"):
        self.desk, self.language = desk, language

    def run(self, args, context):
        conversation = context.conversation or ""
        existing = [t for t in self.desk.open_for(conversation) if t.category == args.category]
        # The note is the passenger's own words; without one, fall back to the passenger's language,
        # never to detect_language("") which would answer an empty string with "en".
        language = args.language or (detect_language(args.note) if args.note else None) or self.language
        ticket = self.desk.create(
            category=args.category, note=args.note or "", conversation=conversation,
            language=language, place_id=context.location_place_id, floor_id=context.floor_id,
            x=context.x, y=context.y, flight_id=context.flight_id)
        return {
            "ticket": ticket.to_dict(),
            "confirmation": ticket.message,
            # A repeated call is one passenger, not two tickets: say "already called" instead.
            "duplicate": any(t.id == ticket.id for t in existing),
            "categories": categories(),
            "source_ids": [],
        }

    def for_model(self, result):
        if "error" in result:
            return result
        ticket = result["ticket"]
        return {"ticket_id": ticket["id"], "category": ticket["category"],
                "category_title": ticket["category_title"], "status": ticket["status"],
                "duplicate": result["duplicate"], "confirmation": result["confirmation"],
                "staff_hint": ticket["staff_hint"]}


# ------------------------------------------------------------------------ registry
class ToolRegistry:
    def __init__(self, tools: list[Tool]):
        self._tools = {t.name: t for t in tools}

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def schemas(self) -> list[dict[str, Any]]:
        return [t.schema() for t in self._tools.values()]

    def for_model(self, name: str, result: dict[str, Any]) -> dict[str, Any]:
        tool = self._tools.get(name)
        return tool.for_model(result) if tool else result

    async def execute(self, name: str, arguments: Any, context: PassengerContext,
                      timeout: float = 30.0) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return error("unknown_tool", f"Tool '{name}' does not exist")
        try:
            args = tool.Args.model_validate(arguments if isinstance(arguments, dict) else {})
        except ValidationError as exc:
            return error("invalid_arguments", exc.errors()[0].get("msg", "invalid arguments"))
        try:
            call = asyncio.to_thread(tool.run, args, context.model_copy(deep=True))
            result = await asyncio.wait_for(call, timeout)
            if inspect.isawaitable(result):
                result = await result
            json.dumps(result, ensure_ascii=False, allow_nan=False)
            return result
        except asyncio.TimeoutError:
            return error("tool_timeout", "The tool did not answer in time")
        except Exception:  # noqa: BLE001 - a broken tool must not break the chat
            log.exception("Tool failed: %s", name)
            return error("tool_failed", "Backend function failed")
