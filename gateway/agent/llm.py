"""Language-model clients. The agent depends only on the LLMClient interface,
so the local Ollama model can be swapped for any other provider."""
from __future__ import annotations

from abc import ABC, abstractmethod

import httpx


class AgentError(RuntimeError):
    """Known failure with a stable code; the API maps codes to HTTP statuses."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class LLMClient(ABC):
    name: str = "llm"

    @abstractmethod
    async def complete(self, system: str, messages: list[dict[str, str]]) -> str:
        """Return the model's raw text reply (expected to be one JSON object)."""

    async def close(self) -> None:  # pragma: no cover - default no-op
        return None


class OllamaClient(LLMClient):
    """Local model served by Ollama (https://ollama.com), default llama3.2."""

    def __init__(self, base_url: str, model: str, timeout_s: float = 120.0):
        self.name = f"ollama:{model}"
        self.model = model
        self._url = base_url.rstrip("/") + "/api/chat"
        self._http = httpx.AsyncClient(timeout=timeout_s, trust_env=False)

    async def complete(self, system: str, messages: list[dict[str, str]]) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "stream": False,
            "format": "json",                       # Ollama forces a single JSON object
            "options": {"temperature": 0.2, "num_ctx": 8192},
        }
        try:
            response = await self._http.post(self._url, json=payload)
            response.raise_for_status()
            return response.json()["message"]["content"]
        except httpx.TimeoutException:
            raise AgentError("llm_timeout", "The model did not answer in time") from None
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise AgentError("llm_unavailable",
                                 f"Model '{self.model}' is not installed: run `ollama pull {self.model}`") from None
            raise AgentError("llm_unavailable", "The model server returned an error") from None
        except httpx.HTTPError:
            raise AgentError("llm_unavailable", "Cannot reach Ollama: is it running?") from None
        except (KeyError, ValueError):
            raise AgentError("invalid_response", "Unexpected reply from Ollama") from None

    async def close(self) -> None:
        await self._http.aclose()
