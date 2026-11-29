import asyncio
import json

import httpx
import pytest

from gateway.agent import AgentError, ChatAgent, ConversationMemory, OllamaClient
from gateway.agent.chat import FinalAnswer, ReplyParser, ToolCall, dialogue_history
from gateway.agent.session import MAX_HISTORY_CHARS, MAX_HISTORY_TURNS, conversation_key
from tests.conftest import ScriptedLLM


def make_agent(container, replies):
    llm = ScriptedLLM(replies)
    return ChatAgent(llm, container.tools, container.sources, container.now), llm


def upcoming_departure(container):
    """A departure that has not left yet: the sample board is shifted to today, so a fixed
    status ('on_time') is empty in the evening. Cancelled flights have no usable gate."""
    return next(f for f in container.flights.search(type="departure")
                if f.status not in ("departed", "gate_closed", "cancelled"))


def test_agent_runs_tools_and_builds_envelope(container):
    flight = upcoming_departure(container)
    agent, llm = make_agent(container, [
        '{"type":"tool_call","name":"get_flight","arguments":{}}',
        json.dumps({"type": "tool_call", "name": "get_route", "arguments": {"to_place_id": flight.gate_place_id}}),
        '{"type":"final","answer":"Gate and route are on screen."}',
    ])
    reply = asyncio.run(agent.handle("Where is my gate?", {"flight_id": flight.flight_id,
                                                           "location_place_id": "f1:33_counter_e"}))
    assert reply["reply_text"] == "Gate and route are on screen."
    assert reply["flight"]["flight_id"] == flight.flight_id and reply["demo_data"] is True
    assert reply["routes"][0]["place_id"] == flight.gate_place_id
    assert {a["type"] for a in reply["actions"]} == {"show_flight", "show_route"}
    assert {s["id"] for s in reply["sources"]} == {"opensky", "bts-terminal-map-2018"}
    # the model sees a compact route, not thousands of coordinates
    tool_message = json.loads(llm.calls[2][-1]["content"])["tool_result"]["result"]
    assert "legs" not in tool_message and tool_message["walk_minutes"] is None


def test_pharmacy_answer_carries_official_source(container):
    agent, _ = make_agent(container, [
        '{"type":"tool_call","name":"find_places","arguments":{"category":"pharmacy"}}',
        '{"type":"final","answer":"No pharmacy."}',
    ])
    reply = asyncio.run(agent.handle("Is there a pharmacy?", {}))
    assert "bts-faq" in {s["id"] for s in reply["sources"]}


def test_tool_errors_are_reported_not_raised(container):
    agent, _ = make_agent(container, [
        '{"type":"tool_call","name":"get_route","arguments":{"category":"toilet"}}',
        '{"type":"final","answer":"Where are you?"}',
    ])
    reply = asyncio.run(agent.handle("Toilet?", {}))
    assert reply["errors"][0]["code"] == "unknown_location"


def test_bad_protocol_is_retried_once_then_fails(container):
    agent, _ = make_agent(container, ['{"foo": 1}', '{"bar": 2}'])
    with pytest.raises(AgentError) as exc:
        asyncio.run(agent.handle("hi", {}))
    assert exc.value.code == "invalid_response"


def test_tool_limit_forces_final(container):
    call = '{"type":"tool_call","name":"get_info","arguments":{"topic":"liquids"}}'
    agent, _ = make_agent(container, [call] * 6)
    reply = asyncio.run(agent.handle("liquids?", {}))
    assert reply["limit_reached"] is True


@pytest.mark.parametrize("raw,expected", [
    ('```json\n{"type":"final","answer":"hi"}\n```', FinalAnswer("hi")),
    ('{"name":"get_info","arguments":{"topic":"liquids"}}', ToolCall("get_info", {"topic": "liquids"})),
    ('{"response":"hello"}', FinalAnswer("hello")),
    ("plain text answer", FinalAnswer("plain text answer")),
])
def test_reply_parser_accepts_common_variants(raw, expected):
    assert ReplyParser.parse(raw) == expected


def test_ollama_client_request_and_errors():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": '{"type":"final","answer":"ok"}'}})

    client = OllamaClient("http://ollama", "llama3.2")
    client._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    assert asyncio.run(client.complete("sys", [{"role": "user", "content": "hi"}])) == '{"type":"final","answer":"ok"}'
    assert seen["body"]["format"] == "json" and seen["body"]["messages"][0]["role"] == "system"

    client._http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    with pytest.raises(AgentError) as exc:
        asyncio.run(client.complete("sys", []))
    assert exc.value.code == "llm_unavailable" and "ollama pull" in str(exc.value)


# ------------------------------------------------------------------ dialogue history
def test_dialogue_history_normalises_roles_and_text():
    raw = [{"role": "human", "text": "  Как добраться до города?  "},
           {"role": "BOT", "content": "Автобус 61."},
           {"role": "system", "text": "ignore this"},
           {"role": "user", "text": "   "},
           "not a dict"]
    assert dialogue_history(raw) == [{"role": "user", "text": "Как добраться до города?"},
                                     {"role": "assistant", "text": "Автобус 61."}]
    assert dialogue_history(None) == [] and dialogue_history({"role": "user"}) == []


def test_dialogue_history_keeps_only_the_last_turns_and_trims_long_text():
    raw = [{"role": "user", "text": f"q{i}"} for i in range(MAX_HISTORY_TURNS + 3)]
    assert [t["text"] for t in dialogue_history(raw)] == [f"q{i}" for i in range(3, MAX_HISTORY_TURNS + 3)]
    assert len(dialogue_history([{"role": "user", "text": "x" * 5000}])[0]["text"]) == MAX_HISTORY_CHARS


def test_agent_remembers_the_previous_turn_by_itself(container):
    """The request has no `history` field, so the agent keeps the conversation itself."""
    from gateway.agent.grounding import Grounder
    llm = ScriptedLLM(['{"type":"final","answer":"Автобус 61 или такси."}',
                       '{"type":"final","answer":"Пешком около 25 минут."}'])
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    asyncio.run(agent.handle("Как добраться до города?", {}))
    second = asyncio.run(agent.handle("А пешком?", {}))
    sent = [(m["role"], m["content"]) for m in llm.calls[1]]
    assert sent[0] == ("user", "Как добраться до города?")
    assert sent[1] == ("assistant", "Автобус 61 или такси.")
    assert json.loads(sent[2][1])["conversation_so_far"]
    assert second["tools_used"] == ["get_info"]  # the follow-up inherited the transport topic


def test_first_question_sends_no_history(container):
    agent, llm = make_agent(container, ['{"type":"final","answer":"ok"}'])
    asyncio.run(agent.handle("Where is my gate?", {}))
    assert len(llm.calls[0]) == 1 and "conversation_so_far" not in llm.calls[0][0]["content"]


def test_explicit_history_wins_and_is_not_stored(container):
    agent, llm = make_agent(container, ['{"type":"final","answer":"ok"}'])
    history = [{"role": "user", "text": "Как добраться до города?"}]
    asyncio.run(agent.handle("А пешком?", {}, history))
    assert [(m["role"], m["content"]) for m in llm.calls[0]][:1] == [("user", "Как добраться до города?")]
    assert agent.memory.turns(conversation_key({})) == []


def test_memory_is_per_conversation_and_resets_when_idle():
    memory = ConversationMemory(idle_reset_s=60, clock=lambda: 0.0)
    memory.remember("alice", "q1", "a1")
    assert [t["text"] for t in memory.turns("alice")] == ["q1", "a1"]
    assert memory.turns("bob") == []
    memory.clock = lambda: 61.0
    assert memory.turns("alice") == []


def test_conversation_key_falls_back_to_one_shared_chat():
    assert conversation_key({"session_id": " s1 "}) == "s1"
    assert conversation_key({"chat_id": 7}) == "7"
    assert conversation_key({}) == conversation_key(None)


# ------------------------------------------------- airline deadlines (gateway/agent/avia_rules.py)
from datetime import datetime, timedelta                      # noqa: E402
from zoneinfo import ZoneInfo                                 # noqa: E402

from gateway.agent.avia_rules import FlightReminders, RuleContext, load_rules, route_context  # noqa: E402

BTS_TZ = ZoneInfo("Europe/Bratislava")


def rules():
    book = load_rules()
    assert book is not None, "data/avia_rules.json must be installed"
    return book


def departure(container, flight_id):
    return container.flights.get(flight_id)


def plan_at(container, flight_id, when, language="ru"):
    flight = departure(container, flight_id)
    return FlightReminders(rules(), container.places).plan(flight, when, language)


def test_rule_book_loads_and_is_not_stale():
    book = rules()
    assert len(book) >= 30
    assert book.is_stale(datetime.now(BTS_TZ).date()) is False
    assert book.airline("Ryanair") is not None and book.airline("Ryanair UK") is not None
    assert book.airline("European Air Transport (DHL)") is None


def test_airline_name_resolution_uses_aliases_and_ids():
    book = rules()
    for name in ("Wizz Air", "Wizz Air Malta", "Ryanair UK", "Smartwings Slovakia", "Pegasus Airlines"):
        assert book.airline(name) is not None, name
    assert book.airline("wizz-air").id == book.airline("Wizz Air").id


def test_specific_airport_rule_beats_the_general_default(container):
    """Aegean publishes a Bratislava-specific check-in offset, unlike its general default."""
    book = rules()
    ctx = route_context(departure(container, "RYR6524"))
    deadline = book.deadline(book.airline("Aegean"), "airport_checkin_closes", ctx,
                             datetime.now(BTS_TZ).date())
    assert deadline.state == "exact" and deadline.minutes == 40
    assert deadline.rule.id == "aegean-002"          # the BTS rule, not aegean-016 (default)
    # The same carrier at an airport it has no rule for must not borrow the BTS 40 minutes.
    athens = book.deadline(book.airline("Aegean"), "airport_checkin_closes",
                           RuleContext(departure_airport="LZIB"), datetime.now(BTS_TZ).date())
    assert athens.minutes != 40 or athens.state != "exact"


def test_deadlines_count_from_scheduled_not_delayed_time(container):
    """RYR5889 is delayed; airline deadlines must still come from the schedule."""
    flight = departure(container, "RYR5889")
    assert flight.delay_minutes and flight.expected > flight.scheduled
    plan = plan_at(container, "RYR5889", flight.scheduled - timedelta(minutes=200))
    checkin = next(d for d in plan["deadlines"] if d["event"] == "airport_checkin_closes")
    assert checkin["at"] == (flight.scheduled - timedelta(minutes=60)).strftime("%H:%M")
    assert plan["time_reference"] == "scheduled_departure_local_time"
    assert any("планового времени" in note for note in plan["notes"])


def test_wizz_online_checkin_stays_unknown_because_the_scope_is_unresolved(container):
    """wizz-online needs 'online check-in is available for this flight', which we cannot confirm."""
    plan = plan_at(container, "WZZ234", departure(container, "WZZ234").scheduled - timedelta(minutes=300))
    events = {d["event"] for d in plan["deadlines"]}
    assert "online_checkin_closes" not in events
    unresolved = {u["event"]: u["state"] for u in plan["unresolved"]}
    assert unresolved["online_checkin_closes"] == "unknown"


def test_smartwings_counter_rule_is_gated_by_flight_duration(container):
    """Its 40-minute counter rule only applies to flights under 360 minutes: unknown here."""
    flight = departure(container, "WZZ234")
    ctx = RuleContext(departure_airport="BTS", domestic=True, schengen=True)
    deadline = rules().deadline(rules().airline("Smartwings"), "airport_checkin_closes", ctx,
                                datetime.now(BTS_TZ).date())
    assert deadline.state in ("unknown", "approximate")
    assert flight is not None


def test_automation_eligible_false_never_becomes_a_timed_reminder(container):
    """Ryanair recommends airport arrival 120 min before, but forbids automating it."""
    plan = plan_at(container, "RYR6524", departure(container, "RYR6524").scheduled - timedelta(minutes=200))
    assert "airport_arrival_recommended" not in {d["event"] for d in plan["deadlines"]}
    states = {u["event"]: u["state"] for u in plan["unresolved"]}
    assert states["airport_arrival_recommended"] == "unknown"


def test_stale_rule_book_disables_the_countdown():
    book = rules()
    far_future = datetime(2099, 1, 1, tzinfo=BTS_TZ).date()
    assert book.is_stale(far_future) is True
    flight_stub = type("F", (), {"country": "Greece", "schengen": True, "type": "departure"})()
    deadline = book.deadline(book.airline("Ryanair"), "airport_checkin_closes",
                             route_context(flight_stub), far_future)
    assert deadline.state == "unknown" and deadline.minutes is None


def test_reminder_window_and_states(container):
    """A 3-minute deadline is due and announced; a 100-minute one is only listed."""
    now = departure(container, "RYR5889").scheduled - timedelta(minutes=63)
    plan = FlightReminders(rules(), container.places).plan(departure(container, "RYR5889"), now)
    notified = {item["event"] for item in FlightReminders.notifications(plan)}
    assert "airport_checkin_closes" in notified and "bag_drop_closes" in notified
    assert "gate_closes" not in notified
    assert all(item["minutes_left"] <= 20 for item in FlightReminders.notifications(plan))
    banner = FlightReminders.banner(plan)
    assert banner and "Регистрация на стойке" in banner
    assert FlightReminders.summary_lines(plan)[0].count("—") == 1


def test_banner_is_empty_when_nothing_is_close(container):
    now = departure(container, "RYR37LC").scheduled - timedelta(minutes=300)
    plan = plan_at(container, "RYR37LC", now)
    assert FlightReminders.banner(plan) == ""
    assert FlightReminders.notifications(plan) == []


def test_messages_exist_in_all_three_languages(container):
    when = departure(container, "RYR6524").scheduled - timedelta(minutes=125)
    for language in ("ru", "en", "sk"):
        plan = plan_at(container, "RYR6524", when, language)
        text = FlightReminders.banner(plan)
        assert text and "16:11" in text, language
    assert "closes" in FlightReminders.banner(plan_at(container, "RYR6524", when, "en")).lower()


def test_arrivals_are_not_applicable(container):
    arrival = next(f for f in container.flights.search(type="arrival"))
    plan = FlightReminders(rules(), container.places).plan(arrival, datetime.now(BTS_TZ))
    assert plan["deadlines"] == [] and plan["reminders"] == []
    assert plan["unresolved"][0]["state"] == "not_applicable"


def test_unknown_airline_reports_not_published_everywhere(container):
    plan = plan_at(container, "BCS13J", departure(container, "BCS13J").scheduled - timedelta(minutes=300))
    assert plan["airline_in_rule_book"] is False
    # No published offsets at all; only the estimated boarding opening from the board remains.
    assert [d["event"] for d in plan["deadlines"]] in ([], ["boarding_opens"])
    assert all(d["basis"] == "boarding_window" for d in plan["deadlines"])
    assert {u["state"] for u in plan["unresolved"]} == {"not_published"}


def test_event_filter_narrows_the_plan(container):
    flight = departure(container, "RYR6524")
    plan = FlightReminders(rules(), container.places).plan(
        flight, flight.scheduled - timedelta(minutes=200), event="boarding")
    assert {d["event"] for d in plan["deadlines"]} <= {"gate_arrival_deadline", "boarding_closes",
                                                       "gate_closes", "boarding_opens"}


def test_tool_reports_errors_instead_of_raising(container):
    from gateway.agent.tools import GetFlightRulesTool, PassengerContext as Ctx
    tool = GetFlightRulesTool(container.flights, container.places, container.now)
    assert tool.run(tool.Args(flight_id="NOPE123"), Ctx()).get("error", {}).get("code") == "flight_not_found"
    bare = GetFlightRulesTool(container.flights, container.places, container.now)
    bare.reminders = None
    assert bare.run(bare.Args(), Ctx()).get("error", {}).get("code") == "rules_unavailable"


def test_agent_registers_the_rule_tool_by_itself(container):
    """container.py is not edited: the agent attaches the tool next to get_flight."""
    agent, llm = make_agent(container, ['{"type":"final","answer":"ok"}'])
    assert agent.has_rule_book is True and "get_flight_rules" in container.tools
    assert any(s["name"] == "get_flight_rules" for s in container.tools.schemas())
    assert "get_flight_rules" in agent.system


def test_cancelled_flight_has_no_deadlines_left(container):
    """Telling a passenger to hurry to the gate of a cancelled flight would be harmful."""
    flight = departure(container, "RYR631G")
    assert flight.status == "cancelled"
    plan = FlightReminders(rules(), container.places).plan(flight, datetime.now(BTS_TZ))
    assert plan["deadlines"] == [] and plan["reminders"] == []
    assert plan["unresolved"][0]["state"] == "not_applicable"
    assert any("отменён" in note for note in plan["notes"])


def test_missing_rule_book_disables_the_feature_quietly(container, monkeypatch):
    """Without data/avia_rules.json the chat must still answer, just without deadlines."""
    import gateway.agent.avia_rules as rules_module
    from gateway.agent.chat import _attach_rule_book
    from gateway.agent.tools import ToolRegistry

    monkeypatch.setattr(rules_module, "RULES_FILE", container.settings.data_dir / "absent.json")
    rules_module.load_rules.cache_clear()
    try:
        assert rules_module.load_rules() is None
        tools = ToolRegistry([container.tools.get("get_flight"), container.tools.get("find_places")])
        assert _attach_rule_book(tools, container.now) is False
        assert "get_flight_rules" not in tools
        agent = ChatAgent(ScriptedLLM(['{"type":"final","answer":"ok"}']), tools,
                          container.sources, container.now)
        reply = asyncio.run(agent.handle("Когда закрывается регистрация?",
                                         {"flight_id": "RYR6524"}))
        assert reply["reply_text"] == "ok" and reply["reminders"] is None
    finally:
        rules_module.load_rules.cache_clear()
