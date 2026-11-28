import asyncio
import json

from gateway.agent import ChatAgent
from gateway.agent.grounding import Grounder
from tests.conftest import ScriptedLLM


def ask(container, question, context):
    llm = ScriptedLLM(['{"type":"final","answer":"ok"}'])
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    reply = asyncio.run(agent.handle(question, context))
    facts = json.loads(llm.calls[0][0]["content"]).get("known_facts", [])
    return reply, {(f["tool"], json.dumps(f["arguments"], sort_keys=True)) for f in facts}, facts


def upcoming_departure(container):
    return next(f for f in container.flights.search(type="departure") if f.status in ("on_time", "delayed"))


def test_selected_flight_and_gate_route_are_prefetched(container):
    flight = upcoming_departure(container)
    reply, calls, _ = ask(container, "Где мой гейт и когда посадка?",
                          {"flight_id": flight.flight_id, "location_place_id": "f1:33_counter_e"})
    assert ("get_flight", json.dumps({"flight_id": flight.flight_id})) in calls
    assert reply["flight"]["flight_id"] == flight.flight_id
    assert reply["routes"] and reply["routes"][0]["place_id"] == flight.gate_place_id


def test_country_question_searches_the_board(container):
    reply, calls, facts = ask(container, "Какие рейсы во Францию?", {})
    assert ("search_flights", json.dumps({"country": "France", "type": "departure"}, sort_keys=True)) in calls
    assert reply["flight"] is None


def test_rules_and_places_are_prefetched_with_sources(container):
    reply, calls, _ = ask(container, "Есть ли в аэропорту аптека?", {})
    assert ("get_info", json.dumps({"topic": "pharmacy"})) in calls
    assert "bts-faq" in {s["id"] for s in reply["sources"]}


def test_wheelchair_passenger_gets_assistance_info(container):
    flight = upcoming_departure(container)
    _, calls, _ = ask(container, "Мой рейс отменили. Что делать?",
                      {"flight_id": flight.flight_id, "needs": ["wheelchair"]})
    topics = {json.loads(a)["topic"] for t, a in calls if t == "get_info"}
    assert {"flight_cancelled", "reduced_mobility"} <= topics


def test_model_sees_compact_flight(container):
    flight = upcoming_departure(container)
    _, _, facts = ask(container, "status?", {"flight_id": flight.flight_id})
    seen = facts[0]["result"]
    assert seen["gate"] == flight.gate and "simulated_fields" not in seen and "demo_fields" in seen
