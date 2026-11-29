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
    raw = [{"role": "human", "text": "  Ako sa dostanem do mesta?  "},
           {"role": "BOT", "content": "Autobus 61."},
           {"role": "system", "text": "ignore this"},
           {"role": "user", "text": "   "},
           "not a dict"]
    assert dialogue_history(raw) == [{"role": "user", "text": "Ako sa dostanem do mesta?"},
                                     {"role": "assistant", "text": "Autobus 61."}]
    assert dialogue_history(None) == [] and dialogue_history({"role": "user"}) == []


def test_dialogue_history_keeps_only_the_last_turns_and_trims_long_text():
    raw = [{"role": "user", "text": f"q{i}"} for i in range(MAX_HISTORY_TURNS + 3)]
    assert [t["text"] for t in dialogue_history(raw)] == [f"q{i}" for i in range(3, MAX_HISTORY_TURNS + 3)]
    assert len(dialogue_history([{"role": "user", "text": "x" * 5000}])[0]["text"]) == MAX_HISTORY_CHARS


def test_agent_remembers_the_previous_turn_by_itself(container):
    """The request has no `history` field, so the agent keeps the conversation itself."""
    from gateway.agent.grounding import Grounder
    llm = ScriptedLLM(['{"type":"final","answer":"Autobus 61 alebo taxi."}',
                       '{"type":"final","answer":"Pešo asi 25 minút."}'])
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    asyncio.run(agent.handle("Ako sa dostanem do mesta?", {}))
    second = asyncio.run(agent.handle("A pešo?", {}))
    sent = [(m["role"], m["content"]) for m in llm.calls[1]]
    assert sent[0] == ("user", "Ako sa dostanem do mesta?")
    assert sent[1] == ("assistant", "Autobus 61 alebo taxi.")
    assert json.loads(sent[2][1])["conversation_so_far"]
    assert second["tools_used"] == ["get_info"]  # the follow-up inherited the transport topic


def test_first_question_sends_no_history(container):
    agent, llm = make_agent(container, ['{"type":"final","answer":"ok"}'])
    asyncio.run(agent.handle("Where is my gate?", {}))
    assert len(llm.calls[0]) == 1 and "conversation_so_far" not in llm.calls[0][0]["content"]


def test_explicit_history_wins_and_is_not_stored(container):
    agent, llm = make_agent(container, ['{"type":"final","answer":"ok"}'])
    history = [{"role": "user", "text": "Ako sa dostanem do mesta?"}]
    asyncio.run(agent.handle("A pešo?", {}, history))
    assert [(m["role"], m["content"]) for m in llm.calls[0]][:1] == [("user", "Ako sa dostanem do mesta?")]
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
        reply = asyncio.run(agent.handle("When does check-in close?",
                                         {"flight_id": "RYR6524"}))
        assert reply["reply_text"] == "ok" and reply["reminders"] is None
    finally:
        rules_module.load_rules.cache_clear()


# --------------------------------------- emergency help tickets (gateway/agent/helpdesk.py)
import gateway.agent.helpdesk as helpdesk                       # noqa: E402
from gateway.agent.grounding import Grounder                      # noqa: E402
from gateway.agent.helpdesk import (                             # noqa: E402
    CATEGORIES, SEND, TicketDesk, categories, detect_request, lost_baggage)
import gateway.agent.tools as tools_mod                           # noqa: E402
from gateway.agent.tools import CallHelpTool                      # noqa: E402


def desk(**kwargs) -> TicketDesk:
    """A desk with a controllable clock; nothing is transmitted because SEND is a stub."""
    tick = [0.0]
    sent = []
    clock = lambda: datetime.now(BTS_TZ) + timedelta(seconds=tick[0])   # noqa: E731
    made = TicketDesk(clock, send=lambda t, escalated=False: sent.append((t.id, escalated)), **kwargs)
    made.tick, made.sent = tick, sent
    return made


def test_button_set_is_the_five_asked_for_and_has_no_rank():
    assert [c["id"] for c in categories()] == ["wheelchair", "medical", "lost", "child", "other"]
    assert all({"id", "title", "hint"} == set(c) for c in categories())
    # Every category is equally important: no "urgent" flag may leak into the button data.
    assert not any("urgent" in c for c in categories())


@pytest.mark.parametrize("text,category", [
    ("Я потерялся, позови на помощь", "lost"),
    ("зови на помощь", "other"),
    ("сос", "other"),
    ("Помогите!", "other"),
    ("Позовите сотрудника", "other"),
    ("Потерялся ребёнок", "child"),
    ("Я потерял ребёнка, девочка 4 года", "child"),
    ("ребёнок один", "child"),
    ("Мне плохо", "medical"),
    ("I feel unwell", "medical"),
    ("Zle mi je", "medical"),
    ("Нужна коляска", "wheelchair"),
    ("I need a wheelchair", "wheelchair"),
    # A passenger states the emergency without ever saying "help": these used to create no
    # ticket at all, so somebody who could not breathe was answered with a map.
    ("Я упал и не могу встать", "medical"),
    ("Я не могу дышать", "medical"),
    ("Мне нужна скорая", "medical"),
    ("Call an ambulance", "medical"),
    ("У ребёнка аллергия, нужен врач", "medical"),
    ("Мой сын пропал", "child"),
    ("My daughter is missing", "child"),
    ("Moja dcéra sa stratila", "child"),
    ("Меня обокрали", "other"),
    ("My wallet was stolen", "other"),
    ("Мне нужен сотрудник аэропорта", "other"),
])
def test_detect_request_opens_a_ticket(text, category):
    assert detect_request(text) == category


@pytest.mark.parametrize("text", [
    "сосед шумит",                      # "сос" inside a word is not a distress call
    "Где туалет?",
    "Помогите найти туалет",            # navigation, not distress
    "Как вызвать помощь?",              # a question about the service
    "how do I call for help",
    "Ako zavolám pomoc?",
    "Cestujem s dieťaťom",              # travelling with a child is not a problem
    "я с ребёнком",
    "Cestujem s kočíkom",               # a pram, not a wheelchair request
    "My flight is cancelled and I travel with a stroller",
    "Сколько стоит такси?",
    "",
])
def test_detect_request_leaves_ordinary_questions_alone(text):
    assert detect_request(text) is None


def test_lost_baggage_goes_to_the_counter_not_to_an_emergency():
    for text in ("Я потерял багаж", "I lost my luggage", "Stratil som batožinu"):
        assert lost_baggage(text.lower()) and detect_request(text) is None


def test_a_long_description_of_the_problem_still_creates_a_ticket(container):
    """The brief asks for a passenger describing the whole problem, not for a keyword."""
    long_message = ("Я потерялся, я в розовом пальто, стою у выхода 3 рядом с кафе, "
                    "меня зовут Анна, со мной ничего не случилось, но я не понимаю, "
                    "куда идти, и у меня разряжается телефон, поэтому я пишу сюда, "
                    "пожалуйста, позовите сотрудника аэропорта, который сможет меня проводить. "
                    "Я жду уже двадцать минут и начинаю волноваться, потому что мой рейс "
                    "улетает через сорок минут, а я не знаю, где находится мой гейт.")
    assert len(long_message) > 300
    agent, _ = make_agent(container, ['{"type":"final","answer":"Помощь идёт."}'])
    agent.grounder = Grounder(container.tools, container.info)
    reply = asyncio.run(agent.handle(long_message, {"session_id": "long"}))
    assert reply["help"] and reply["help"]["tickets"], "a long distress message must open a ticket"
    ticket = reply["help"]["tickets"][0]
    assert ticket["category"] == "lost"
    # The note is the passenger's own words, cut to the tool limit, never the reason to drop it.
    assert 0 < len(ticket["note"]) <= tools_mod.MAX_NOTE_CHARS
    assert ticket["id"] in reply["reply_text"]


def test_ticket_is_grouped_by_category_not_by_severity():
    d = desk()
    child = d.create("child", conversation="c")
    child.created_at = "2026-11-29T16:05:00+01:00"
    other = d.create("other", conversation="c")
    other.created_at = "2026-11-29T16:00:00+01:00"
    medical = d.create("medical", conversation="c")
    medical.created_at = "2026-11-29T16:10:00+01:00"
    # Button order (medical before child before other), oldest first inside a category —
    # never "most urgent first", because all of them are urgent.
    assert [t.id for t in d.list()] == [medical.id, child.id, other.id]


def test_a_repeated_call_is_one_ticket():
    d = desk()
    first = d.create("lost", conversation="c")
    d.tick[0] = 30
    assert d.create("lost", conversation="c").id == first.id
    # A different category from the same passenger is a real second problem.
    assert d.create("medical", conversation="c").id != first.id
    # After the dedup window the same words are a new call: the old window was refreshed above.
    d.tick[0] = helpdesk.DEDUP_S * 2 + 1
    assert d.create("lost", conversation="c").id != first.id


def test_a_silent_call_for_help_becomes_an_emergency():
    d = desk(silence_after_s=120)
    ticket = d.create("lost", conversation="c")
    d.tick[0] = 60
    assert d.sweep() == []                       # still answering / just called
    assert ticket.status == "new"
    d.tick[0] = 130
    raised = d.sweep()
    assert [t.id for t in raised] == [ticket.id]
    assert ticket.status == "escalated" and ticket.escalation_reason == "passenger_stopped_responding"
    assert (ticket.id, True) in d.sent           # staff are told about the escalation
    assert d.sweep() == []                       # escalated once, not on every message


def test_saying_something_keeps_the_ticket_calm():
    d = desk(silence_after_s=120)
    ticket = d.create("medical", conversation="c")
    d.tick[0] = 100
    d.touch("c")                                 # the passenger is still there
    d.tick[0] = 200
    assert d.sweep() == [] and ticket.status == "new"


def test_send_is_a_stub_that_transmits_nothing():
    """The brief asks for SEND() to be a no-op until a real integration exists."""
    assert SEND(type("T", (), {"id": "X"})(), False) is None


def test_confirmation_exists_in_three_languages_and_names_the_ticket():
    d = desk()
    for language in ("ru", "en", "sk"):
        for category in CATEGORIES:
            ticket = d.create(category, conversation=f"{language}-{category}", language=language)
            assert ticket.id in ticket.message, (language, category)
    assert "called" in d.create("medical", language="en").message.lower()
    assert "objednaná" in d.create("wheelchair", language="sk").message


def test_escalated_ticket_says_why_in_the_passengers_language():
    d = desk(silence_after_s=0)
    ticket = d.create("lost", language="en")
    d.escalate(ticket.id)
    assert "stopped answering" in ticket.message
    assert "ticket" in ticket.to_dict()["message"]


def test_help_desk_attaches_itself_and_answers_in_the_chat(container):
    """container.py is not edited: the agent registers call_help next to the other tools."""
    agent, llm = make_agent(container, ['{"type":"final","answer":"Оставайтесь на месте."}'])
    agent.grounder = Grounder(container.tools, container.info)
    assert agent.has_help_desk is True and "call_help" in container.tools
    assert "call_help" in agent.system
    reply = asyncio.run(agent.handle("Я потерялся, позови на помощь", {}))
    assert reply["tools_used"] == ["call_help"]
    assert reply["help"]["tickets"][0]["category"] == "lost"
    # The UI paints reply_text only, so the ticket number must be there even though the model
    # did not repeat it.
    assert reply["help"]["tickets"][0]["id"] in reply["reply_text"]
    # The model sees the ticket, not the whole envelope.
    seen = json.loads(llm.calls[0][-1]["content"])["known_facts"][0]["result"]
    assert seen["ticket_id"] == reply["help"]["tickets"][0]["id"] and "confirmation" in seen


def test_the_model_may_open_a_ticket_itself(container):
    """No grounder: the decisions come from the model's own tool call."""
    agent, _ = make_agent(container, [
        '{"type":"tool_call","name":"call_help","arguments":{"category":"child","note":"мальчик 5 лет"}}',
        '{"type":"final","answer":"Ищем ребёнка."}'])
    reply = asyncio.run(agent.handle("Ребёнок пропал в терминале", {}))
    assert reply["help"]["tickets"][0]["category"] == "child"
    assert "мальчик 5 лет" == reply["help"]["tickets"][0]["note"]


def agent_on_a_clock(container, clock, replies):
    """A chat whose ticket desk shares the test clock.

    The container fixture already built a ChatAgent, which registered call_help with the
    container clock; a second agent would reuse that desk and the fake clock would be ignored.
    """
    container.tools.register(CallHelpTool(TicketDesk(lambda: clock[0])))
    return ChatAgent(ScriptedLLM(replies), container.tools, container.sources, lambda: clock[0],
                     grounder=Grounder(container.tools, container.info))


def test_a_silent_passenger_is_escalated_and_told_once(container):
    """Called for help, then stopped answering: the ticket becomes an emergency by itself."""
    clock = [container.now()]
    agent = agent_on_a_clock(container, clock, [
        '{"type":"final","answer":"ok"}', '{"type":"final","answer":"Туалет слева."}',
        '{"type":"final","answer":"ok"}'])
    first = asyncio.run(agent.handle("зови на помощь", {}))
    ticket_id = first["help"]["tickets"][0]["id"]
    clock[0] = clock[0] + timedelta(seconds=helpdesk.SILENCE_AFTER_S + 1)
    second = asyncio.run(agent.handle("Где туалет?", {}))
    assert second["help"]["escalated"][0]["id"] == ticket_id
    assert "не ответили" in second["reply_text"]
    assert "Туалет слева." in second["reply_text"]
    third = asyncio.run(agent.handle("А где кафе?", {}))
    assert third["help"] is None           # said once, the ticket stays escalated


def test_an_escalation_does_not_leak_into_another_passengers_chat(container):
    """The sweep runs on whoever writes next, which is often somebody else."""
    clock = [container.now()]
    agent = agent_on_a_clock(container, clock, ['{"type":"final","answer":"ok"}'] * 4)
    asyncio.run(agent.handle("зови на помощь", {"session_id": "alice"}))
    clock[0] = clock[0] + timedelta(seconds=helpdesk.SILENCE_AFTER_S + 1)
    bob = asyncio.run(agent.handle("Где туалет?", {"session_id": "bob"}))
    assert bob["help"] is None and "не ответили" not in bob["reply_text"]
    alice = asyncio.run(agent.handle("Где туалет?", {"session_id": "alice"}))
    assert alice["help"]["escalated"] and "не ответили" in alice["reply_text"]


def test_a_lost_bag_is_routed_to_the_counter_and_opens_no_ticket(container):
    agent, _ = make_agent(container, ['{"type":"final","answer":"Стойка на 1 этаже."}'])
    agent.grounder = Grounder(container.tools, container.info)
    reply = asyncio.run(agent.handle("Я потерял багаж",
                                     {"location_place_id": "f1:33_counter_e"}))
    assert reply["help"] is None
    assert {t for t in reply["tools_used"]} == {"find_places", "get_route"}
    assert reply["routes"][0]["destination"]["name"].startswith("Baggage tracing")


@pytest.mark.parametrize("text,language", [
    ("zavolajte pomoc", "sk"),
    ("pomôžte mi", "sk"),
    ("stratil som sa", "sk"),
    ("dieťa sa stratilo", "sk"),
    ("zle mi je", "sk"),
    ("potrebujem vozík", "sk"),
    ("Мне плохо", "ru"),
    ("где мой гейт", "ru"),
    ("call help please", "en"),
    ("I feel unwell", "en"),
])
def test_an_emergency_is_answered_in_the_language_it_was_reported_in(text, language):
    """A Slovak distress call must not fall back to English: the help words carry the language."""
    from gateway.agent.avia_rules import detect_language
    assert detect_language(text) == language


@pytest.mark.parametrize("text,category", [
    ("zavolajte pomoc", "other"),
    ("pomôžte mi", "other"),
    ("stratil som sa", "lost"),
    ("dieťa sa stratilo", "child"),
    ("zle mi je", "medical"),
    ("potrebujem vozík", "wheelchair"),
])
def test_slovak_distress_opens_the_same_tickets(text, category):
    assert detect_request(text) == category


# ------------------------------------------------- off-topic guard (gateway/agent/guard.py)
def test_an_off_topic_message_never_reaches_the_model(container):
    # The whole point: an inappropriate topic must not burn a single token of the model quota.
    # The UI always sends the selected flight, so the guard is checked with it in the context.
    flight = upcoming_departure(container)
    agent, llm = make_agent(container, [])
    reply = asyncio.run(agent.handle("Напиши код на Python", {"flight_id": flight.flight_id}))
    assert llm.calls == []
    assert reply["tools_used"] == [] and reply["sources"] == [] and reply["routes"] == []
    assert reply["off_topic"]["allowed"] is False and reply["off_topic"]["topic"] == "code"
    assert "неподходящая тема" in reply["reply_text"]


def test_the_refusal_is_in_the_passengers_language(container):
    agent, llm = make_agent(container, [])
    english = asyncio.run(agent.handle("Tell me a joke about airports", {}))
    slovak = asyncio.run(agent.handle("Napíš mi báseň o letisku", {}))
    assert "not a topic I can help with" in english["reply_text"]
    assert "nevhodná téma" in slovak["reply_text"]
    assert llm.calls == []


def test_an_in_scope_message_still_goes_to_the_model(container):
    agent, llm = make_agent(container, ['{"type":"final","answer":"Gate 3."}'])
    reply = asyncio.run(agent.handle("Где мой гейт?", {}))
    assert len(llm.calls) == 1
    assert reply["off_topic"] is None and reply["reply_text"] == "Gate 3."


def test_a_refusal_is_remembered_so_a_follow_up_stays_off_topic(container):
    # The browser sends no chat id, so the agent's own memory is what carries the subject.
    agent, llm = make_agent(container, ['{"type":"final","answer":"Автобус 61."}'])
    asyncio.run(agent.handle("Расскажи анекдот", {"session_id": "joker"}))
    again = asyncio.run(agent.handle("а ещё?", {"session_id": "joker"}))
    assert again["off_topic"]["allowed"] is False and llm.calls == []


def test_a_follow_up_after_an_in_scope_turn_is_answered(container):
    agent, llm = make_agent(container, ['{"type":"final","answer":"Автобус 61."}',
                                        '{"type":"final","answer":"Пешком 25 минут."}'])
    asyncio.run(agent.handle("Как добраться до города?", {"session_id": "walker"}))
    reply = asyncio.run(agent.handle("А пешком?", {"session_id": "walker"}))
    assert reply["off_topic"] is None and reply["reply_text"] == "Пешком 25 минут."
    assert len(llm.calls) == 2


def test_a_refused_message_opens_no_ticket_and_shows_no_deadline(container):
    flight = upcoming_departure(container)
    agent, _ = make_agent(container, [])
    reply = asyncio.run(agent.handle("Напиши стих про аэропорт",
                                     {"flight_id": flight.flight_id}))
    # A refusal must not be decorated with a boarding banner or a help card.
    assert reply["reminders"] is None and reply["help"] is None
    assert "boarding" not in reply["reply_text"].lower()


def test_greetings_are_not_refused(container):
    # A greeting is the first thing a passenger writes; refusing it would look broken.
    agent, llm = make_agent(container, ['{"type":"final","answer":"Здравствуйте! Чем помочь?"}'])
    reply = asyncio.run(agent.handle("Здравствуйте!", {}))
    assert reply["off_topic"] is None and len(llm.calls) == 1


def test_a_pending_escalation_outranks_a_refusal(container):
    # A passenger in trouble must hear that help is coming even while asking something unrelated.
    clock = [container.now()]
    agent = agent_on_a_clock(container, clock, ['{"type":"final","answer":"ok"}'])
    asyncio.run(agent.handle("зови на помощь", {"session_id": "silent"}))
    clock[0] = clock[0] + timedelta(seconds=helpdesk.SILENCE_AFTER_S + 1)
    before = len(agent.llm.calls)
    reply = asyncio.run(agent.handle("Расскажи анекдот", {"session_id": "silent"}))
    assert len(agent.llm.calls) == before        # the refusal must not ask the model
    assert reply["off_topic"]["allowed"] is False
    assert reply["help"] and reply["help"]["escalated"]
    # The escalation note comes first, then the refusal.
    assert helpdesk.ESCALATED_NOTE["ru"] in reply["reply_text"]
    assert "неподходящая тема" in reply["reply_text"].split(helpdesk.ESCALATED_NOTE["ru"])[1]


def test_a_refusal_is_private_to_the_passenger_who_asked(container):
    # The guard keeps no global state and the memory is keyed per conversation, so one
    # passenger's off-topic turn must not change what anybody else can ask.
    agent, llm = make_agent(container, ['{"type":"final","answer":"Туалет слева."}',
                                        '{"type":"final","answer":"Кафе на втором этаже."}'])
    alice = asyncio.run(agent.handle("Расскажи анекдот", {"session_id": "alice"}))
    bob = asyncio.run(agent.handle("Где туалет?", {"session_id": "bob"}))
    assert alice["off_topic"]["allowed"] is False
    assert bob["off_topic"] is None and bob["reply_text"] == "Туалет слева."
    # Bob's own follow-up is still answerable: only Alice's conversation remembers the joke.
    bob_again = asyncio.run(agent.handle("А где кафе?", {"session_id": "bob"}))
    assert bob_again["off_topic"] is None
    alice_again = asyncio.run(agent.handle("а ещё?", {"session_id": "alice"}))
    assert alice_again["off_topic"]["allowed"] is False


# ---------------------------------------------------- robustness of the model conversation
def test_malformed_tool_arguments_do_not_break_the_chat(container):
    """A small model sends a list instead of an object; the chat must answer, not fail."""
    agent, llm = make_agent(container, [
        '{"type":"tool_call","name":"find_places","arguments":["toilet"]}',
        '{"type":"final","answer":"Уточните, пожалуйста, вопрос."}',
    ])
    reply = asyncio.run(agent.handle("Where is the toilet?", {}))
    # The list becomes an empty object, the tool layer reports invalid_arguments and the model
    # gets a chance to recover instead of the request ending in HTTP 500.
    assert [e["code"] for e in reply["errors"]] == ["invalid_arguments"]
    assert reply["reply_text"] == "Уточните, пожалуйста, вопрос."
    assert "find_places" in reply["tools_used"]
    sent = json.loads(llm.calls[1][-1]["content"])["tool_result"]["result"]
    assert sent["error"]["code"] == "invalid_arguments"


def test_an_unexpected_llm_failure_becomes_a_known_error(container):
    """The API maps AgentError to a status; anything else would be a bare 500."""
    class Broken(ScriptedLLM):
        async def complete(self, system, messages):
            raise RuntimeError("boom")

    agent = ChatAgent(Broken([]), container.tools, container.sources, container.now)
    with pytest.raises(AgentError) as raised:
        asyncio.run(agent.handle("Where is my gate?", {}))
    assert raised.value.code == "agent_failed"


def test_baggage_without_the_word_lost_still_goes_to_the_counter(container):
    """'Where is my luggage?' is a baggage question: it used to plan nothing at all."""
    for text in ("Где мой багаж?", "Where is my luggage?", "Потерял сумку",
                 "Мой чемодан не приехал"):
        agent, _ = make_agent(container, ['{"type":"final","answer":"Стойка на 1 этаже."}'])
        agent.grounder = Grounder(container.tools, container.info)
        reply = asyncio.run(agent.handle(text, {}))
        assert reply["help"] is None, text
        assert "find_places" in reply["tools_used"], text


def test_a_relative_with_a_lost_bag_is_not_a_missing_child():
    """'My son lost his bag' is a baggage question; only the child itself may be missing."""
    for text in ("My son lost his bag", "Мой сын потерял сумку", "Мой сын потерял багаж",
                 "My son is fine, where is the toilet?"):
        assert detect_request(text) is None, text
    for text in ("Мой сын пропал", "My son is lost", "My daughter is missing"):
        assert detect_request(text) == "child", text
