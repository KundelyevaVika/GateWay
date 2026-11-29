import asyncio
import json

from gateway.agent import ChatAgent
from gateway.agent.grounding import Grounder
from tests.conftest import ScriptedLLM


def ask(container, question, context=None, history=None):
    llm = ScriptedLLM(['{"type":"final","answer":"ok"}'])
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    reply = asyncio.run(agent.handle(question, context or {}, history))
    first = llm.calls[0][-1]
    facts = json.loads(first["content"]).get("known_facts", [])
    return reply, {(f["tool"], json.dumps(f["arguments"], sort_keys=True)) for f in facts}, facts


def topics(calls):
    return {json.loads(a)["topic"] for t, a in calls if t == "get_info"}


def upcoming_departure(container):
    """Status-agnostic: the sample board is shifted to today, so 'on_time' can be empty late.
    Cancelled flights are skipped because they have no usable gate."""
    return next(f for f in container.flights.search(type="departure")
                if f.status not in ("departed", "gate_closed", "cancelled"))


def test_selected_flight_and_gate_route_are_prefetched(container):
    flight = upcoming_departure(container)
    reply, calls, _ = ask(container, "Kde je moja brána a kedy je nástup?",
                          {"flight_id": flight.flight_id, "location_place_id": "f1:33_counter_e"})
    assert ("get_flight", json.dumps({"flight_id": flight.flight_id})) in calls
    assert reply["flight"]["flight_id"] == flight.flight_id
    assert reply["routes"] and reply["routes"][0]["place_id"] == flight.gate_place_id


def test_country_question_searches_the_board(container):
    reply, calls, facts = ask(container, "Ktoré lety idú do Francúzska?", {})
    assert ("search_flights", json.dumps({"country": "France", "type": "departure"}, sort_keys=True)) in calls
    assert reply["flight"] is None


def test_rules_and_places_are_prefetched_with_sources(container):
    reply, calls, _ = ask(container, "Je na letisku lekáreň?", {})
    assert ("get_info", json.dumps({"topic": "pharmacy"})) in calls
    assert "bts-faq" in {s["id"] for s in reply["sources"]}


def test_wheelchair_passenger_gets_assistance_info(container):
    flight = upcoming_departure(container)
    _, calls, _ = ask(container, "Môj let zrušili. Čo mám robiť?",
                      {"flight_id": flight.flight_id, "needs": ["wheelchair"]})
    topics = {json.loads(a)["topic"] for t, a in calls if t == "get_info"}
    assert {"flight_cancelled", "reduced_mobility"} <= topics


def test_model_sees_compact_flight(container):
    flight = upcoming_departure(container)
    _, _, facts = ask(container, "status?", {"flight_id": flight.flight_id})
    seen = facts[0]["result"]
    assert seen["gate"] == flight.gate and "simulated_fields" not in seen and "demo_fields" in seen


# ---------------------------------------------------------------- demo questions (EN / SK)
def test_slovak_toilets_and_cafe_are_found(container):
    _, calls, _ = ask(container, "Kde sú toalety?")
    assert ("find_places", json.dumps({"category": "toilet"})) in calls
    _, calls, _ = ask(container, "Kde sa najem?")
    assert ("find_places", json.dumps({"category": "cafe"})) in calls


def test_slovak_cancellation_with_stroller_gets_rules_and_assistance(container):
    _, calls, _ = ask(container, "Let zrušili, čo mám robiť? Cestujem s kočíkom.")
    assert {"flight_cancelled", "reduced_mobility"} <= topics(calls)


def test_stroller_in_english_also_gets_assistance_info(container):
    _, calls, _ = ask(container, "My flight is cancelled and I travel with a stroller")
    assert {"flight_cancelled", "reduced_mobility"} <= topics(calls)


def test_transport_to_the_city_in_both_languages(container):
    for question in ("How do I get to the city centre?", "Ako sa dostanem do centra?"):
        _, calls, _ = ask(container, question)
        assert "transport_city" in topics(calls), question


def test_liquids_question_in_slovak_reaches_the_rule(container):
    _, calls, _ = ask(container, "Môžem si vziať lieky?")
    assert "liquids" in topics(calls)


def test_extra_vocabulary_finds_topics_and_cities(container):
    _, calls, _ = ask(container, "Kde je úschovňa?")
    assert "left_luggage" in topics(calls)
    _, calls, _ = ask(container, "Which flights go to Nice?")
    assert ("search_flights", json.dumps({"city": "Nice", "type": "departure"}, sort_keys=True)) in calls


def test_follow_up_inherits_the_topic_from_history(container):
    history = [{"role": "user", "text": "Ako sa dostanem do mesta?"},
               {"role": "assistant", "text": "Autobus 61 alebo taxi."}]
    for question in ("A pešo?", "Koľko to stojí?", "And on foot?"):
        _, calls, _ = ask(container, question, history=history)
        assert "transport_city" in topics(calls), question


def test_follow_up_without_history_finds_no_topic(container):
    _, calls, _ = ask(container, "Koľko to stojí?")
    assert "transport_city" not in topics(calls)
