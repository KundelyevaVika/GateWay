"""Hackathon / OpenAI-compatible model API: settings from .env, client protocol, health check."""
import asyncio
import json

import httpx
import pytest

from gateway.agent.llm import AgentError
from gateway.agent.openai_client import OpenAICompatibleClient
from gateway.api.container import Container
from gateway.api.llm_health import OpenAIHealthCheck
from gateway.config import Settings, load_dotenv


def client_with(handler) -> OpenAICompatibleClient:
    return OpenAICompatibleClient("https://api.example/v1", "secret", "team-model",
                                  http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_client_sends_openai_request_and_reads_reply():
    seen = {}

    def handler(request):
        seen["url"], seen["auth"] = str(request.url), request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"type":"final","answer":"hi"}'}}]})

    reply = asyncio.run(client_with(handler).complete("sys", [{"role": "user", "content": "hello"}]))
    assert reply == '{"type":"final","answer":"hi"}'
    assert seen["url"] == "https://api.example/v1/chat/completions" and seen["auth"] == "Bearer secret"
    assert seen["body"]["model"] == "team-model" and seen["body"]["response_format"] == {"type": "json_object"}


def test_client_retries_without_json_mode_if_unsupported():
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append("response_format" in body)
        if "response_format" in body:
            return httpx.Response(400, text="response_format is not supported")
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    asyncio.run(client_with(handler).complete("sys", []))
    assert calls == [True, False]


@pytest.mark.parametrize("status,needle", [(401, "key"), (404, "LLM_MODEL"), (429, "rate limit"), (503, "waking")])
def test_client_explains_api_errors(status, needle, monkeypatch):
    import gateway.agent.openai_client as oc
    monkeypatch.setattr(oc, "MAX_WAIT_S", 0.0)
    with pytest.raises(AgentError) as exc:
        asyncio.run(client_with(lambda r: httpx.Response(status)).complete("sys", []))
    assert exc.value.code == "llm_unavailable" and needle in str(exc.value)


def health_with(handler, model="team-model"):
    return OpenAIHealthCheck("https://api.example/v1", "secret", model,
                             http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_health_check_for_api():
    models = lambda r: httpx.Response(200, json={"data": [{"id": "team-model"}, {"id": "other"}]})  # noqa: E731
    assert asyncio.run(health_with(models).check())["ready"] is True
    wrong = asyncio.run(health_with(models, model="nope").check())
    assert wrong["reason"] == "model_not_available" and "team-model" in wrong["available"]
    assert asyncio.run(health_with(lambda r: httpx.Response(401)).check())["reason"] == "api_key_rejected"


def test_settings_from_dotenv_choose_api(tmp_path, monkeypatch):
    # Clear every LLM variable: the developer's own .env (e.g. PERUN_API_KEY) must not leak in.
    for key in ("LLM_PROVIDER", "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "PERUN_BASE_URL", "PERUN_API_KEY",
                "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_API_BASE", "OPENAI_MODEL"):
        monkeypatch.delenv(key, raising=False)
    env = tmp_path / ".env"
    env.write_text('# from the hackathon page\nOPENAI_BASE_URL=https://api.example/v1\nOPENAI_API_KEY="k-123"\n'
                   "LLM_MODEL=team-model\n", encoding="utf-8")
    load_dotenv(env)
    monkeypatch.setattr("gateway.config.load_dotenv", lambda *a, **k: None)  # ignore the real project .env
    settings = Settings.from_env()
    assert settings.llm_provider == "openai" and settings.llm_api_key == "k-123"
    assert settings.llm_base_url == "https://api.example/v1" and settings.llm_model == "team-model"


def test_container_uses_api_client_when_configured(settings):
    from dataclasses import replace
    api = replace(settings, llm_provider="openai", llm_base_url="https://api.example/v1",
                  llm_api_key="k", llm_model="team-model")
    c = Container(api)
    assert isinstance(c.llm, OpenAICompatibleClient) and isinstance(c.llm_health, OpenAIHealthCheck)
    with pytest.raises(RuntimeError):
        Container(replace(api, llm_model=""))


def test_perun_env_names_and_reasoning(tmp_path, monkeypatch):
    for key in ("LLM_PROVIDER", "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "LLM_REASONING_EFFORT",
                "PERUN_BASE_URL", "PERUN_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_API_BASE"):
        monkeypatch.delenv(key, raising=False)
    env = tmp_path / ".env"
    env.write_text("PERUN_BASE_URL=https://api.telit-hackathon2026.com/v1\nPERUN_API_KEY=sk-test\n"
                   "LLM_MODEL=deepseek-v4.1-flash\nLLM_REASONING_EFFORT=low\n", encoding="utf-8")
    load_dotenv(env)
    s = Settings.from_env()
    assert (s.llm_provider, s.llm_api_key, s.llm_model, s.llm_reasoning_effort) == \
        ("openai", "sk-test", "deepseek-v4.1-flash", "low")
    for key in ("PERUN_BASE_URL", "PERUN_API_KEY", "LLM_MODEL", "LLM_REASONING_EFFORT"):
        monkeypatch.delenv(key, raising=False)


def test_waking_model_is_retried_and_thinking_removed(monkeypatch):
    import gateway.agent.openai_client as oc
    monkeypatch.setattr(oc, "MAX_WAIT_S", 0.0)
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body.get("reasoning_effort"))
        if len(calls) == 1:
            return httpx.Response(503, headers={"Retry-After": "30"}, text="model is waking up")
        if len(calls) == 2:
            return httpx.Response(400, text="unknown parameter reasoning_effort")
        return httpx.Response(200, json={"choices": [{"message": {
            "content": '<think>user wants a gate</think>{"type":"final","answer":"Gate 3"}'}}]})

    client = OpenAICompatibleClient("https://api.example/v1", "k", "m", reasoning_effort="low",
                                    http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    assert asyncio.run(client.complete("sys", [])) == '{"type":"final","answer":"Gate 3"}'
    assert calls == ["low", "low", None]
