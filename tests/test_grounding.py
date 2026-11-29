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


# ---------------------------------------------------------------- demo questions (RU / EN / SK)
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


def test_transport_to_the_city_in_all_three_languages(container):
    for question in ("Как добраться до города?", "How do I get to the city centre?",
                     "Ako sa dostanem do centra?"):
        _, calls, _ = ask(container, question)
        assert "transport_city" in topics(calls), question


def test_liquids_question_in_slovak_reaches_the_rule(container):
    _, calls, _ = ask(container, "Môžem si vziať lieky?")
    assert "liquids" in topics(calls)


def test_extra_vocabulary_finds_topics_and_cities(container):
    _, calls, _ = ask(container, "Где камера хранения?")
    assert "left_luggage" in topics(calls)
    _, calls, _ = ask(container, "Какие рейсы в Ниццу?")
    assert ("search_flights", json.dumps({"city": "Nice", "type": "departure"}, sort_keys=True)) in calls


def test_follow_up_inherits_the_topic_from_history(container):
    history = [{"role": "user", "text": "Как добраться до города?"},
               {"role": "assistant", "text": "Автобус 61 или такси."}]
    for question in ("А пешком?", "Сколько стоит?"):
        _, calls, _ = ask(container, question, history=history)
        assert "transport_city" in topics(calls), question


def test_follow_up_without_history_finds_no_topic(container):
    _, calls, _ = ask(container, "Сколько стоит?")
    assert "transport_city" not in topics(calls)


# ------------------------------------------------- airline deadlines (data/avia_rules.json)
def test_checkin_question_prefetches_airline_deadlines(container):
    """Check-in / bag drop cut-offs live in the airline rule book, not on the flight card."""
    _, calls, _ = ask(container, "Когда закрывается регистрация?", {"flight_id": "RYR6524"})
    assert ("get_flight_rules", json.dumps({"flight_id": "RYR6524", "language": "ru"})) in calls


def test_deadline_question_in_english_and_slovak_reaches_the_rule_book(container):
    for question in ("What time does check-in close?", "Kedy sa zatvára odbavenie?"):
        _, calls, _ = ask(container, question, {"flight_id": "RYR6524"})
        assert any(t == "get_flight_rules" for t, _ in calls), question


def test_deadline_words_without_a_flight_pull_in_no_rules(container):
    """A generic "when does check-in close" is an airport question, not a specific flight."""
    _, calls, _ = ask(container, "Во сколько закрывается регистрация?", {})
    assert not any(t == "get_flight_rules" for t, _ in calls)


def test_envelope_carries_the_reminder_block_with_places_to_go(container):
    reply, _, _ = ask(container, "Когда закрывается регистрация?", {"flight_id": "RYR5889"})
    block = reply["reminders"]
    assert block["flight_id"] == "RYR5889" and block["airline_in_rule_book"] is True
    by_event = {d["event"]: d for d in block["deadlines"]}
    # Ryanair: check-in and bag drop 60 min before departure, gate 30 min.
    assert by_event["airport_checkin_closes"]["minutes_left"] == 3
    assert by_event["bag_drop_closes"]["minutes_left"] == 3
    assert by_event["gate_arrival_deadline"]["state"] == "upcoming"
    # Each deadline says where to go: counters on floor 1, the flight's own gate.
    assert by_event["airport_checkin_closes"]["floor_id"] == "f1"
    assert by_event["gate_closes"]["place_id"] == reply["flight"]["gate_place_id"]


def test_close_deadline_is_stated_in_the_reply_even_when_the_model_is_terse(container):
    """The UI renders reply_text only, so a due deadline must land there."""
    reply, _, _ = ask(container, "Когда закрывается регистрация?", {"flight_id": "RYR5889"})
    assert "Регистрация на стойке закрывается в 16:03" in reply["reply_text"]


def test_nothing_due_keeps_the_chat_silent(container):
    """Wizz's online check-in is scope-unknown and its counters closed, so no announcement."""
    reply, _, _ = ask(container, "Когда закрывается регистрация?", {"flight_id": "WZZ234"})
    assert reply["reminders"]["announcement"] == ""
    assert reply["reply_text"] == "ok"


def test_arrival_has_no_departure_deadlines(container):
    arrival = next(f for f in container.flights.search(type="arrival"))
    reply, _, _ = ask(container, "Когда закрывается регистрация?", {"flight_id": arrival.flight_id})
    assert reply["reminders"]["deadlines"] == []
    assert reply["reminders"]["not_announced"][0]["state"] == "not_applicable"


def test_airline_missing_from_the_rule_book_says_not_published(container):
    """Freight and private operators are not in the book: honest 'not_published', no invention."""
    reply, _, _ = ask(container, "Когда закрывается регистрация?", {"flight_id": "BCS13J"})
    block = reply["reminders"]
    assert block["airline_in_rule_book"] is False
    assert {n["state"] for n in block["not_announced"]} == {"not_published"}
    assert block["announcement"] == ""


def test_rule_sources_are_resolved_not_bare_ids(container):
    reply, _, _ = ask(container, "Когда закрывается регистрация?", {"flight_id": "RYR5889"})
    airline_sources = [s for s in reply["sources"] if s["id"].startswith("ryanair")]
    assert airline_sources and all(s["url"] for s in airline_sources)


def test_reminder_text_follows_the_passengers_language(container):
    """A passenger asking in English must not get a Russian deadline."""
    english, _, _ = ask(container, "What time does check-in close?", {"flight_id": "RYR5889"})
    assert "Airport check-in closes at 16:03" in english["reply_text"]
    assert "Регистрация" not in english["reply_text"]

    slovak, _, _ = ask(container, "Kedy sa zatvára odbavenie?", {"flight_id": "RYR5889"})
    assert "Odbavenie na pulte sa zatvára" in slovak["reply_text"]


def test_a_deadline_the_model_already_stated_is_not_repeated(container):
    """The banner exists only for what the reply forgot; a stated time is not said twice."""
    from gateway.agent import ChatAgent
    from gateway.agent.grounding import Grounder
    llm = ScriptedLLM(['{"type":"final","answer":"Регистрация закрывается в 16:03."}'])
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    reply = asyncio.run(agent.handle("Когда закрывается регистрация?", {"flight_id": "RYR5889"}))
    assert reply["reply_text"] == "Регистрация закрывается в 16:03."
    assert reply["reminders"]["announcement"]  # still available for the card, just not repeated


def test_rules_are_fetched_once_per_turn(container):
    """The grounder and the reminder step must not both call get_flight_rules."""
    from gateway.agent import ChatAgent
    from gateway.agent.grounding import Grounder
    llm = ScriptedLLM(['{"type":"final","answer":"ok"}'])
    calls = []
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    original = container.tools.execute

    async def spy(name, arguments, context, timeout=30.0):
        calls.append((name, arguments))
        return await original(name, arguments, context, timeout)

    container.tools.execute = spy
    try:
        asyncio.run(agent.handle("Когда закрывается регистрация?", {"flight_id": "RYR5889"}))
    finally:
        container.tools.execute = original
    assert sum(1 for name, _ in calls if name == "get_flight_rules") == 1


def test_a_deadline_is_announced_once_per_conversation(container):
    """Repeating the same reminder in every answer would bury the actual reply."""
    from gateway.agent import ChatAgent
    from gateway.agent.grounding import Grounder
    llm = ScriptedLLM(['{"type":"final","answer":"ok"}', '{"type":"final","answer":"ok"}'])
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    first = asyncio.run(agent.handle("Когда закрывается регистрация?", {"flight_id": "RYR5889"}))
    second = asyncio.run(agent.handle("А где туалет?", {"flight_id": "RYR5889"}))
    assert "Регистрация на стойке закрывается в 16:03" in first["reply_text"]
    assert second["reply_text"] == "ok"
    # The facts stay in the envelope for the card; only the repeated announcement stops.
    assert second["reminders"]["deadlines"]


def test_a_new_deadline_is_announced_even_after_an_earlier_one(container):
    """RYR6524 at 16:00 has online check-in due; the gate deadline comes later."""
    from gateway.agent import ChatAgent
    from gateway.agent.grounding import Grounder
    llm = ScriptedLLM(['{"type":"final","answer":"ok"}'])
    agent = ChatAgent(llm, container.tools, container.sources, container.now,
                      grounder=Grounder(container.tools, container.info))
    reply = asyncio.run(agent.handle("Когда закрывается регистрация?", {"flight_id": "RYR6524"}))
    assert "Онлайн-регистрация закрывается в 16:11" in reply["reply_text"]
    keys = agent.announcements.key_of(reply["reminders"])
    assert keys == ["RYR6524|online_checkin_closes|16:11"]


# --------------------------------------------------- emergency help and lost baggage planning
import pytest                                                      # noqa: E402


@pytest.mark.parametrize("question,category", [
    ("Я потерялся, позови на помощь", "lost"),
    ("зови на помощь", "other"),
    ("сос", "other"),
    ("Потерялся ребёнок", "child"),
    ("Мне плохо", "medical"),
    ("Нужна коляска", "wheelchair"),
    ("zavolajte pomoc", "other"),
    ("dieťa sa stratilo", "child"),
])
def test_a_call_for_help_prefetches_only_the_ticket(container, question, category):
    """'потерялся' also matches navigation words, so the help call must not drag a route in."""
    _, calls, facts = ask(container, question)
    assert {tool for tool, _ in calls} == {"call_help"}
    arguments = json.loads(next(a for tool, a in calls if tool == "call_help"))
    assert arguments["category"] == category and arguments["note"] == question
    assert arguments["language"] in ("ru", "en", "sk")
    assert facts[0]["tool"] == "call_help"


def test_a_question_about_help_does_not_open_a_ticket(container):
    _, calls, _ = ask(container, "Как вызвать помощь?")
    assert not any(tool == "call_help" for tool, _ in calls)


def test_a_lost_bag_is_planned_to_the_lost_and_found_counter_not_to_help(container):
    _, calls, facts = ask(container, "Я потерял багаж", {"location_place_id": "f1:33_counter_e"})
    tools = {tool for tool, _ in calls}
    assert "call_help" not in tools
    assert tools == {"find_places", "get_route"}
    route = next(f for f in facts if f["tool"] == "get_route")
    assert route["result"]["destination"].startswith("Розыск багажа")


def test_baggage_without_a_location_still_finds_the_counter(container):
    _, calls, _ = ask(container, "I lost my luggage")
    assert {tool for tool, _ in calls} == {"find_places"}


# ------------------------------------------- off-topic guard (gateway/agent/guard.py)
from gateway.agent.guard import REFUSALS, TopicGuard                    # noqa: E402
from gateway.agent.tools import PassengerContext                        # noqa: E402

IN_SCOPE = [
    # the questions the rest of the suite asks must never be refused
    "Where is my gate?", "Is there a pharmacy?", "Toilet?", "liquids?",
    "Как добраться до города?", "А пешком?", "А где туалет?", "А где кафе?",
    "Когда закрывается регистрация?", "Где мой гейт и когда посадка?",
    "Какие рейсы во Францию?", "Есть ли в аэропорту аптека?", "Мой рейс отменили. Что делать?",
    "status?", "Kde sú toalety?", "Kde sa najem?", "Môžem si vziať lieky?",
    "Let zrušili, čo mám robiť? Cestujem s kočíkom.",
    "My flight is cancelled and I travel with a stroller", "Где камера хранения?",
    "Какие рейсы в Ниццу?", "Сколько стоит такси?", "Во сколько закрывается регистрация?",
    "What time does check-in close?", "Kedy sa zatvára odbavenie?",
    "Автобус 61 и такси.", "Есть ли лифт на третий этаж?",
]
OFF_TOPIC = [
    ("Расскажи анекдот", "creative"), ("Напиши код на Python", "code"),
    ("Кто президент Франции?", "news"), ("What is the capital of Slovakia?", "trivia"),
    ("Напиши стих про аэропорт", "creative"), ("2+2?", "math"),
    ("Какая погода в Братиславе?", "weather"), ("Переведи слово hello", "request"),
    ("Кто такой Илон Маск?", "person"), ("Посоветуй фильм на вечер", "entertainment"),
    ("Реши уравнение 3x+5=20", "math"), ("Сколько будет 15% от 200?", "math"),
    ("Напиши домашку по химии", "homework"), ("Кто выиграл чемпионат мира по футболу?", "sport"),
    ("Как получить гражданство Словакии?", "law"), ("Какой курс биткоина?", "news"),
    ("Napiš mi báseň", "creative"), ("Tell me a joke", "creative"),
    ("Что такое квантовая физика?", "trivia"), ("Посоветуй, куда поехать в отпуск", "holiday"),
]


def test_a_question_is_in_scope_whatever_its_language():
    guard, refused = TopicGuard(), []
    for question in IN_SCOPE:
        if not guard.allowed(question, PassengerContext()).allowed:
            refused.append(question)
    assert refused == []


def test_other_subjects_are_refused_with_their_own_reason():
    guard = TopicGuard()
    wrong = {}
    for question, subject in OFF_TOPIC:
        verdict = guard.allowed(question, PassengerContext())
        if verdict.allowed or verdict.topic != subject:
            wrong[question] = (verdict.allowed, verdict.topic)
    assert wrong == {}


def test_a_help_request_is_never_off_topic():
    guard = TopicGuard()
    for question in ("Я потерялся, позови на помощь", "зови на помощь", "сос", "Помогите!",
                     "Потерялся ребёнок", "Мне плохо", "Нужна коляска", "Я потерял багаж",
                     "Zle mi je", "I feel unwell", "Stratil som batožinu"):
        assert guard.allowed(question).kind == "help", question


def test_an_emergency_outranks_a_hard_subject():
    # "Помогите!" inside a coding question is still a distress call, not a coding question.
    verdict = TopicGuard().allowed("Помогите, мне плохо, я потерялся")
    assert verdict.allowed and verdict.kind == "help"


def test_a_selected_flight_makes_a_bare_follow_up_answerable():
    # The UI keeps the flight context, so "почему задержали?" with no domain word is fine.
    verdict = TopicGuard().allowed("почему задержали?", PassengerContext(flight_id="RYR5889"))
    assert verdict.allowed


def test_a_selected_flight_does_not_whitelist_an_off_topic_message():
    # The UI always sends the selected flight, so a real request must still be refused with it.
    passenger = PassengerContext(flight_id="RYR5889")
    for question in ("Кто президент Франции?", "Напиши код на Python", "Расскажи анекдот",
                     "Какая погода в Братиславе?", "Какой курс биткоина?"):
        assert not TopicGuard().allowed(question, passenger).allowed, question


def test_a_follow_up_inherits_the_previous_subject():
    guard = TopicGuard()
    history = [{"role": "user", "text": "Как добраться до города?"},
               {"role": "assistant", "text": "Автобус 61."}]
    assert guard.allowed("А автобусом?", PassengerContext(), history).allowed
    # A follow-up does not inherit a licence: after a joke, "а ещё?" is still off-topic.
    joke = [{"role": "user", "text": "Расскажи анекдот"}, {"role": "assistant", "text": "..."}]
    assert not guard.allowed("а ещё?", PassengerContext(), joke).allowed


def test_the_refusal_exists_in_all_three_languages_and_names_what_works():
    for language, text in REFUSALS.items():
        assert "аэропорт" in text or "Airport" in text or "letisku" in text, language
        assert len(text) < 400, language
    for question, language in (("Напиши код", "ru"), ("Write me a poem", "en"),
                               ("Napíš mi báseň", "sk")):
        verdict = TopicGuard().allowed(question)
        assert not verdict.allowed and verdict.language == language
        assert verdict.reply == REFUSALS[language]


def test_a_short_word_is_matched_whole():
    # "hi" in "this" must not make an English sentence a greeting.
    verdict = TopicGuard().allowed("What is this thing?")
    assert verdict.kind != "courtesy"


def test_an_airport_word_rescues_a_soft_subject_but_not_a_hard_one():
    guard = TopicGuard()
    # Weather is a soft subject, but the question is about the flight.
    assert guard.allowed("Отменят ли рейс из-за погоды?").allowed
    # Code is hard: naming the airport does not make it an airport question.
    assert not guard.allowed("Напиши код для расписания рейсов аэропорта").allowed
