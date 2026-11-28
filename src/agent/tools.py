"""Allowed application tools. Adapt only the three wrappers to your map API."""
from __future__ import annotations

import asyncio
import inspect
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NearestArgs(Arguments):
    category: Literal["cafe", "toilet", "pharmacy", "checkin", "gate", "info", "atm", "shop"]


class FlightArgs(Arguments):
    flight_id: str = Field(min_length=1, max_length=100)


class ScheduleArgs(Arguments):
    place_id: str = Field(min_length=1, max_length=100)


async def _invoke(function, **kwargs):
    """Run async functions normally; offload blocking synchronous I/O functions."""
    if inspect.iscoroutinefunction(function):
        return await function(**kwargs)
    result = await asyncio.to_thread(function, **kwargs)
    return await result if inspect.isawaitable(result) else result


async def _nearest(args, context, flight):
    from src.map.stubs import get_nearest_point
    return await _invoke(get_nearest_point, category=args.category,
                         user_context=context, flight_data=flight)


async def _flight(args, context, flight):
    from src.map.stubs import get_flight
    return await _invoke(get_flight, flight_id=args.flight_id, flight_data=flight)


async def _schedule(args, context, flight):
    from src.map.stubs import get_schedule
    return await _invoke(get_schedule, place_id=args.place_id)


# Explicit wrappers: never inject arbitrary model arguments into application functions.
_REGISTRY = {
    "get_nearest_point": (NearestArgs, _nearest,
                          "Request a route to the nearest facility of the given category through the existing map module. Do not invent travel times."),
    "get_flight": (FlightArgs, _flight,
                   "Retrieve the specific flight by its context ID. Do not substitute a flight number for its ID."),
    "get_schedule": (ScheduleArgs, _schedule,
                     "Retrieve opening hours for a known facility. Do not claim it is open when its hours are unknown."),
}


def get_tool_schemas() -> list[dict[str, Any]]:
    return [{"name": name, "description": description,
             "parameters": model.model_json_schema()}
            for name, (model, _, description) in _REGISTRY.items()]


async def execute_tool(name: str, arguments: dict, user_context: dict,
                       flight_data: dict | None, timeout: float = 60) -> dict:
    entry = _REGISTRY.get(name)
    if entry is None:
        return {"error": {"code": "unknown_tool", "message": "The requested function is not available"}}
    model, handler, _ = entry
    try:
        parsed = model.model_validate(arguments)
    except ValidationError:
        return {"error": {"code": "invalid_arguments", "message": "Arguments do not match the function schema"}}
    if name == "get_flight":
        selected = user_context.get("flight_id") or (flight_data or {}).get("id") or (flight_data or {}).get(
            "flight_id")
        if selected and parsed.flight_id != selected:
            return {"error": {"code": "flight_mismatch",
                              "message": "The requested flight differs from the selected flight"}}
    try:
        async with asyncio.timeout(timeout):
            # Pass request-local copies; handlers must not mutate caller-owned context.
            result = await handler(parsed, dict(user_context), dict(flight_data) if flight_data else None)
        if not isinstance(result, dict):
            return {"error": {"code": "invalid_tool_result", "message": "The function must return a dictionary"}}
        json.dumps(result, ensure_ascii=False, allow_nan=False)
        return result
    except TimeoutError:
        return {"error": {"code": "tool_timeout", "message": "The function did not respond within the time limit"}}
    except Exception:
        import logging
        logging.getLogger(__name__).exception("Tool failed: %s", name)
        return {"error": {"code": "tool_failed", "message": "Backend function failed"}}
