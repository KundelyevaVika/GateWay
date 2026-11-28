"""Is the AI chat usable right now? Used by GET /api/health (llm_ready) and at start-up.

Lives in the server zone on purpose: it only asks Ollama which models are installed
(GET /api/tags) and never touches the agent code.
"""
from __future__ import annotations

from typing import Any

import httpx


class LLMHealthCheck:
    def __init__(self, ollama_url: str, model: str, timeout_s: float = 3.0,
                 http: httpx.AsyncClient | None = None):
        self.url = ollama_url.rstrip("/") + "/api/tags"
        self.model = model
        self.timeout_s = timeout_s
        self._http = http

    async def check(self) -> dict[str, Any]:
        try:
            if self._http is not None:
                response = await self._http.get(self.url, timeout=self.timeout_s)
            else:
                async with httpx.AsyncClient(trust_env=False) as client:
                    response = await client.get(self.url, timeout=self.timeout_s)
            response.raise_for_status()
            names = [m.get("name", "") for m in response.json().get("models", [])]
        except (httpx.HTTPError, ValueError):
            return {"ready": False, "reason": "ollama_not_running",
                    "hint": "Start Ollama (tray icon or `ollama serve`)."}
        wanted = self.model if ":" in self.model else f"{self.model}:latest"
        if self.model not in names and wanted not in names:
            return {"ready": False, "reason": "model_not_installed",
                    "hint": f"Run `ollama pull {self.model}`.", "installed": names}
        return {"ready": True, "reason": None}


class OpenAIHealthCheck:
    """For an OpenAI-compatible API: is the key accepted and does the model exist? (GET /models)"""

    def __init__(self, base_url: str, api_key: str, model: str, timeout_s: float = 5.0,
                 http: httpx.AsyncClient | None = None):
        self.url = base_url.rstrip("/") + "/models"
        self.headers = {"Authorization": f"Bearer {api_key}"}
        self.model, self.timeout_s, self._http = model, timeout_s, http

    async def models(self) -> list[str]:
        if self._http is not None:
            response = await self._http.get(self.url, headers=self.headers, timeout=self.timeout_s)
        else:
            async with httpx.AsyncClient(trust_env=False) as client:
                response = await client.get(self.url, headers=self.headers, timeout=self.timeout_s)
        response.raise_for_status()
        return [m.get("id", "") for m in response.json().get("data", [])]

    async def check(self) -> dict[str, Any]:
        try:
            names = await self.models()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (401, 403):
                return {"ready": False, "reason": "api_key_rejected", "hint": "Check the API key in .env (PERUN_API_KEY or LLM_API_KEY)."}
            if exc.response.status_code == 404:          # provider without /models: cannot check
                return {"ready": True, "reason": None, "note": "model list not available"}
            return {"ready": False, "reason": "api_error", "hint": f"HTTP {exc.response.status_code}"}
        except (httpx.HTTPError, ValueError):
            return {"ready": False, "reason": "api_unreachable", "hint": "Check LLM_BASE_URL and the internet."}
        if names and self.model not in names:
            return {"ready": False, "reason": "model_not_available",
                    "hint": "Set LLM_MODEL in .env to one of the available models.", "available": names}
        return {"ready": True, "reason": None}


class AlwaysReady:
    """Used when the app runs with a non-Ollama model (tests, other providers)."""

    async def check(self) -> dict[str, Any]:
        return {"ready": True, "reason": None}


def main() -> None:
    """python -m gateway.api.llm_health  -> which model backend is configured and is it ready."""
    import asyncio

    from gateway.config import Settings

    s = Settings.from_env()
    if s.llm_provider == "openai":
        check = OpenAIHealthCheck(s.llm_base_url, s.llm_api_key, s.llm_model or "?")
        print(f"Provider: OpenAI-compatible API at {s.llm_base_url}, model: {s.llm_model or '(LLM_MODEL not set)'}")
        try:
            print("Available models:", ", ".join(asyncio.run(check.models())) or "(none listed)")
        except Exception as exc:  # noqa: BLE001
            print("Cannot list models:", exc)
    else:
        check = LLMHealthCheck(s.ollama_url, s.ollama_model)
        print(f"Provider: Ollama at {s.ollama_url}, model: {s.ollama_model}")
    print("Status:", asyncio.run(check.check()))


if __name__ == "__main__":
    main()
