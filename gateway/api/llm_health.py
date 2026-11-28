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


class AlwaysReady:
    """Used when the app runs with a non-Ollama model (tests, other providers)."""

    async def check(self) -> dict[str, Any]:
        return {"ready": True, "reason": None}
