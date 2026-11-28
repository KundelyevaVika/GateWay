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
