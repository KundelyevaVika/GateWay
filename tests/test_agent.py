import asyncio
import json

import httpx
import pytest

from gateway.agent import AgentError, ChatAgent, OllamaClient
from gateway.agent.chat import FinalAnswer, ReplyParser, ToolCall
from tests.conftest import ScriptedLLM


def make_agent(container, replies):
    llm = ScriptedLLM(replies)
    return ChatAgent(llm, container.tools, container.sources, container.now), llm


def test_agent_runs_tools_and_builds_envelope(container):
    flight = container.flights.search(type="departure", status="on_time")[0]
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
