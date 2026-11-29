"""Application settings, read once from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path = PROJECT_ROOT / ".env") -> None:
    """Read KEY=VALUE lines from .env into os.environ (real environment wins).
    .env is in .gitignore: keys stay on this machine."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        os.environ.setdefault(key, value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    data_dir: Path = PROJECT_ROOT / "data"
    web_dir: Path = PROJECT_ROOT / "gateway" / "web"
    # Airport of the flight board: "EKCH" (Copenhagen) or "LZIB" (Bratislava). See ingest/airports.py
    airport: str = "EKCH"
    timezone: str = ""                  # empty = the airport's own time zone
    # LLM: "ollama" (local) or "openai" (any OpenAI-compatible API, e.g. the hackathon API)
    llm_provider: str = "ollama"
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_reasoning_effort: str = ""      # e.g. "low": less "thinking" before the answer = faster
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

    def sample_file_for(self, airport_code: str) -> Path:
        """Recorded OpenSky day used offline. Bratislava's lives in data/ (made by the data team);
        other airports' samples live in gateway/ingest/samples/<ICAO>.json."""
        code = airport_code.strip().upper()
        if code in ("LZIB", "BTS"):
            return self.data_dir / "opensky_sample.json"
        return PROJECT_ROOT / "gateway" / "ingest" / "samples" / f"{code}.json"

    @property
    def opensky_sample_file(self) -> Path:
        return self.sample_file_for(self.airport)

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        default = cls()
        base_url = (os.getenv("LLM_BASE_URL") or os.getenv("PERUN_BASE_URL") or os.getenv("OPENAI_BASE_URL")
                    or os.getenv("OPENAI_API_BASE") or "")
        api_key = os.getenv("LLM_API_KEY") or os.getenv("PERUN_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
        provider = os.getenv("LLM_PROVIDER") or ("openai" if base_url and api_key else default.llm_provider)
        return cls(
            llm_provider=provider.lower(),
            llm_base_url=base_url,
            llm_api_key=api_key,
            llm_model=os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "",
            llm_reasoning_effort=os.getenv("LLM_REASONING_EFFORT", ""),
            data_dir=Path(os.getenv("GATEWAY_DATA_DIR", default.data_dir)),
            airport=os.getenv("GATEWAY_AIRPORT", "LZIB"),
            timezone=os.getenv("AIRPORT_TIMEZONE", default.timezone),
            ollama_url=os.getenv("OLLAMA_URL", default.ollama_url),
            ollama_model=os.getenv("OLLAMA_MODEL", default.ollama_model),
            llm_timeout_s=float(os.getenv("LLM_TIMEOUT_S", default.llm_timeout_s)),
            opensky_credentials=Path(os.getenv("OPENSKY_CREDENTIALS", default.opensky_credentials)),
            refresh_flights_on_start=os.getenv("REFRESH_FLIGHTS_ON_START", "1") != "0",
            use_bts_board=os.getenv("GATEWAY_BTS_BOARD", "1") != "0",
            bts_refresh_minutes=int(os.getenv("BTS_REFRESH_MINUTES", default.bts_refresh_minutes)),
        )
