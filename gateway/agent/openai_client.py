"""Client for any OpenAI-compatible chat API, e.g. the hackathon's PERUN supercomputer
(https://api.telit-hackathon2026.com/v1). Implements the same LLMClient interface as
OllamaClient, so ChatAgent works with either without changes.

The API key is read from .env by the server and only used server-side: it never reaches the browser.

PERUN specifics handled here:
* models "think" before answering; reasoning_effort="low" makes them faster (dropped automatically
  if a model rejects it) and any <think>...</think> text is removed from the reply;
* a sleeping model answers 503 with Retry-After while it wakes up; 429 means a rate limit:
  both are retried a few times, waiting as the server asks (at most 20 s each).
"""
from __future__ import annotations

import asyncio
import re

import httpx

from gateway.agent.llm import AgentError, LLMClient

THINK_RE = re.compile(r"<think>.*?</think>", re.S)
MAX_RETRIES = 3
MAX_WAIT_S = 20.0


class OpenAICompatibleClient(LLMClient):
    def __init__(self, base_url: str, api_key: str, model: str, timeout_s: float = 120.0,
                 http: httpx.AsyncClient | None = None, reasoning_effort: str | None = None):
        self.model = model
        self.name = f"api:{model}"
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._http = http or httpx.AsyncClient(timeout=timeout_s, trust_env=False)
        self._json_mode = True                 # switched off if the provider rejects response_format
        self._reasoning_effort = reasoning_effort

    def _payload(self, system: str, messages: list[dict[str, str]]) -> dict:
        payload = {"model": self.model, "temperature": 0.2,
                   "messages": [{"role": "system", "content": system}, *messages]}
        if self._json_mode:
            payload["response_format"] = {"type": "json_object"}
        if self._reasoning_effort:
            payload["reasoning_effort"] = self._reasoning_effort
        return payload

    async def complete(self, system: str, messages: list[dict[str, str]]) -> str:
        try:
            for attempt in range(MAX_RETRIES + 1):
                response = await self._http.post(self._url, json=self._payload(system, messages),
                                                 headers=self._headers)
                if response.status_code == 400 and self._drop_unsupported(response.text):
                    continue                                   # retry without the rejected option
                if response.status_code in (429, 503) and attempt < MAX_RETRIES:
                    await asyncio.sleep(self._wait_s(response, attempt))
                    continue
                response.raise_for_status()
                content = response.json()["choices"][0]["message"].get("content") or ""
                return THINK_RE.sub("", content).strip()
            response.raise_for_status()
            return ""
        except httpx.TimeoutException:
            raise AgentError("llm_timeout", "The model API did not answer in time") from None
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code in (401, 403):
                raise AgentError("llm_unavailable", "The model API rejected the key (check the key in .env)") from None
            if code == 404:
                raise AgentError("llm_unavailable", f"Model '{self.model}' not found (check LLM_MODEL)") from None
            if code == 429:
                raise AgentError("llm_unavailable", "Model API rate limit reached, try again shortly") from None
            if code == 503:
                raise AgentError("llm_unavailable", "The model is waking up, try again in a minute") from None
            raise AgentError("llm_unavailable", f"The model API returned HTTP {code}") from None
        except httpx.HTTPError:
            raise AgentError("llm_unavailable", "Cannot reach the model API") from None
        except (KeyError, IndexError, ValueError):
            raise AgentError("invalid_response", "Unexpected reply from the model API") from None

    def _drop_unsupported(self, error_text: str) -> bool:
        text = error_text.lower()
        if self._json_mode and "response_format" in text:
            self._json_mode = False
            return True
        if self._reasoning_effort and "reasoning" in text:
            self._reasoning_effort = None
            return True
        return False

    @staticmethod
    def _wait_s(response: httpx.Response, attempt: int) -> float:
        try:
            wait = float(response.headers.get("retry-after", ""))
        except ValueError:
            wait = 2.0 * (attempt + 1)
        return max(0.0, min(wait, MAX_WAIT_S))

    async def close(self) -> None:
        await self._http.aclose()
