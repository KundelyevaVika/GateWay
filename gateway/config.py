"""Application settings, read once from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    data_dir: Path = PROJECT_ROOT / "data"
    web_dir: Path = PROJECT_ROOT / "gateway" / "web"
    timezone: str = "Europe/Bratislava"
    # LLM (Ollama running on the server machine)
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    llm_timeout_s: float = 120.0
    agent_total_timeout_s: float = 240.0
    agent_max_tool_calls: int = 4
    # Flights
    opensky_credentials: Path = PROJECT_ROOT / "credentials.json"
    refresh_flights_on_start: bool = True
    # Official bts.aero departures board (live gates/statuses). Off by default: see ingest/bts_board.py
    use_bts_board: bool = False
    bts_refresh_minutes: int = 5

    @property
    def flights_file(self) -> Path:
        return self.data_dir / "flights.json"

    @property
    def opensky_sample_file(self) -> Path:
        return self.data_dir / "opensky_sample.json"

    @classmethod
    def from_env(cls) -> "Settings":
        default = cls()
        return cls(
            data_dir=Path(os.getenv("GATEWAY_DATA_DIR", default.data_dir)),
            timezone=os.getenv("AIRPORT_TIMEZONE", default.timezone),
            ollama_url=os.getenv("OLLAMA_URL", default.ollama_url),
            ollama_model=os.getenv("OLLAMA_MODEL", default.ollama_model),
            llm_timeout_s=float(os.getenv("LLM_TIMEOUT_S", default.llm_timeout_s)),
            opensky_credentials=Path(os.getenv("OPENSKY_CREDENTIALS", default.opensky_credentials)),
            refresh_flights_on_start=os.getenv("REFRESH_FLIGHTS_ON_START", "1") != "0",
            use_bts_board=os.getenv("GATEWAY_BTS_BOARD", "0") == "1",
            bts_refresh_minutes=int(os.getenv("BTS_REFRESH_MINUTES", default.bts_refresh_minutes)),
        )
