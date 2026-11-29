"""Builds every object once and wires them together (simple dependency injection)."""
from __future__ import annotations

from datetime import datetime
from typing import Callable
from zoneinfo import ZoneInfo

from gateway.agent import ChatAgent, LLMClient, OllamaClient, ToolRegistry
from gateway.agent.grounding import Grounder
from gateway.agent.tools import FindPlacesTool, GetFlightTool, GetInfoTool, GetRouteTool, SearchFlightsTool
from gateway.agent.openai_client import OpenAICompatibleClient
from gateway.api.llm_health import AlwaysReady, LLMHealthCheck, OpenAIHealthCheck
from gateway.config import Settings
from gateway.ingest.airports import AirportProfile, get_profile
from gateway.ingest.bts_board import BtsBoardClient
from gateway.ingest.converter import FlightConverter
from gateway.ingest.opensky import OpenSkyClient
from gateway.ingest.updater import FlightUpdater
from gateway.repositories import FlightRepository, InfoRepository, MapRepository
from gateway.services import FlightService, Graph, InfoService, PlaceService, RoutePlanner, SourceCatalog
from gateway.services.info import OPENSKY_SOURCE


class Container:
    def __init__(self, settings: Settings, llm: LLMClient | None = None,
                 clock: "Callable[[], datetime] | None" = None):
        self.settings = settings
        self._clock = clock
        self.airport = get_profile(settings.airport)
        self.tz = ZoneInfo(settings.timezone or self.airport.timezone)

        # data
        self.maps = MapRepository(settings.data_dir)
        self.info_repo = InfoRepository(settings.data_dir / "info.json")
        self.flight_repo = FlightRepository(settings.flights_file)

        # services
        self.graph = Graph(self.maps.graph)
        self.places = PlaceService(self.maps, self.graph)
        self.planner = RoutePlanner(self.graph, self.places)
        self.flights = FlightService(self.flight_repo, self.now)
        self.info = InfoService(self.info_repo)
        map_source = self.maps.map_source()
        self.sources = SourceCatalog([map_source, OPENSKY_SOURCE, *self.info_repo.sources])

        # flight ingestion
        self.flight_updater = FlightUpdater(
            repo=self.flight_repo,
            converter=FlightConverter(self.places, self.tz, self.airport),
            client=OpenSkyClient(settings.opensky_credentials),
            sample_path=settings.opensky_sample_file,
            clock=self.now,
            board=BtsBoardClient() if settings.use_bts_board and self.airport.has_bts_board else None,
            board_refresh_minutes=settings.bts_refresh_minutes,
        )
        self._boards: dict[str, tuple[AirportProfile, FlightService, FlightUpdater]] = {}

        # assistant
        self.llm, self.llm_health = (llm, AlwaysReady()) if llm else self._make_llm(settings)
        if llm is not None and isinstance(llm, OllamaClient):
            self.llm_health = LLMHealthCheck(settings.ollama_url, settings.ollama_model)
        self.tools = ToolRegistry([
            GetFlightTool(self.flights),
            SearchFlightsTool(self.flights),
            FindPlacesTool(self.places, self.info, map_source.id),
            GetRouteTool(self.planner, map_source.id),
            GetInfoTool(self.info),
        ])
        self.agent = ChatAgent(self.llm, self.tools, self.sources, self.now,
                               grounder=Grounder(self.tools, self.info),
                               max_tool_calls=settings.agent_max_tool_calls,
                               total_timeout_s=settings.agent_total_timeout_s)
        self._custom_agents: dict[str, ChatAgent] = {}

    def llm_providers(self) -> dict[str, Any]:
        providers: list[dict[str, str]] = []
        has_perun = bool(self.settings.llm_base_url and self.settings.llm_api_key)
        default_perun_model = self.settings.llm_model or "deepseek-v4.1-flash"
        if has_perun:
            perun_models = [
                ("deepseek-v4.1-flash", "PERUN • DeepSeek v4.1 Flash"),
                ("gpt-oss-120b", "PERUN • GPT-OSS 120B"),
                ("glm-5.3-flash", "PERUN • GLM 5.3 Flash"),
            ]
            if default_perun_model not in {m for m, _ in perun_models}:
                perun_models.insert(0, (default_perun_model, f"PERUN • {default_perun_model}"))
            for model_id, label in perun_models:
                providers.append({
                    "id": f"perun:{model_id}",
                    "label": label,
                    "backend": "perun",
                    "model": model_id,
                })
        providers.append({
            "id": f"ollama:{self.settings.ollama_model}",
            "label": f"Ollama Local • {self.settings.ollama_model}",
            "backend": "ollama",
            "model": self.settings.ollama_model,
        })
        active_id = (
            f"perun:{default_perun_model}"
            if self.settings.llm_provider == "openai" and has_perun
            else f"ollama:{self.settings.ollama_model}"
        )
        return {"active": active_id, "providers": providers}

    def agent_for(self, provider_id: str | None = None) -> ChatAgent:
        if not provider_id:
            return self.agent
        key = provider_id.strip()
        if not key or key == self.llm_providers()["active"]:
            return self.agent
        if key in self._custom_agents:
            return self._custom_agents[key]
        if key.startswith("perun:") and self.settings.llm_base_url and self.settings.llm_api_key:
            model = key.split(":", 1)[1].strip()
            client = OpenAICompatibleClient(
                self.settings.llm_base_url,
                self.settings.llm_api_key,
                model,
                self.settings.llm_timeout_s,
                reasoning_effort=self.settings.llm_reasoning_effort or None,
            )
            agent = ChatAgent(
                client, self.tools, self.sources, self.now,
                grounder=Grounder(self.tools, self.info),
                max_tool_calls=self.settings.agent_max_tool_calls,
                total_timeout_s=self.settings.agent_total_timeout_s,
            )
            self._custom_agents[key] = agent
            return agent
        if key.startswith("ollama:"):
            model = key.split(":", 1)[1].strip() or self.settings.ollama_model
            client = OllamaClient(self.settings.ollama_url, model, self.settings.llm_timeout_s)
            agent = ChatAgent(
                client, self.tools, self.sources, self.now,
                grounder=Grounder(self.tools, self.info),
                max_tool_calls=self.settings.agent_max_tool_calls,
                total_timeout_s=self.settings.agent_total_timeout_s,
            )
            self._custom_agents[key] = agent
            return agent
        return self.agent

    @staticmethod
    def _make_llm(settings: Settings):
        """Pick the model backend from settings: hackathon/OpenAI-compatible API or local Ollama."""
        if settings.llm_provider == "openai":
            if not (settings.llm_base_url and settings.llm_api_key and settings.llm_model):
                raise RuntimeError("LLM_PROVIDER=openai needs LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in .env")
            return (OpenAICompatibleClient(settings.llm_base_url, settings.llm_api_key, settings.llm_model,
                                           settings.llm_timeout_s,
                                           reasoning_effort=settings.llm_reasoning_effort or None),
                    OpenAIHealthCheck(settings.llm_base_url, settings.llm_api_key, settings.llm_model))
        return (OllamaClient(settings.ollama_url, settings.ollama_model, settings.llm_timeout_s),
                LLMHealthCheck(settings.ollama_url, settings.ollama_model))

    def board_for(self, airport_code: str | None = None,
                  auto_refresh: bool = True) -> tuple[AirportProfile, FlightService, FlightUpdater]:
        if not airport_code:
            return self.airport, self.flights, self.flight_updater
        profile = get_profile(airport_code)
        if profile.icao == self.airport.icao:
            if auto_refresh and not self.flight_repo.exists():
                self.flight_updater.ensure_fresh()
            return self.airport, self.flights, self.flight_updater

        cached = self._boards.get(profile.icao)
        if cached is None:
            tz = ZoneInfo(profile.timezone)
            clock_fn = (lambda tz=tz: self._clock().astimezone(tz)) if self._clock else (lambda tz=tz: datetime.now(tz))
            repo = FlightRepository(self.settings.data_dir / f"flights_{profile.icao}.json")
            updater = FlightUpdater(
                repo=repo,
                converter=FlightConverter(self.places, tz, profile),
                client=OpenSkyClient(self.settings.opensky_credentials),
                sample_path=self.settings.sample_file_for(profile.icao),
                clock=clock_fn,
                board=BtsBoardClient() if self.settings.use_bts_board and profile.has_bts_board else None,
                board_refresh_minutes=self.settings.bts_refresh_minutes,
            )
            service = FlightService(repo, clock_fn)
            cached = (profile, service, updater)
            self._boards[profile.icao] = cached

        if auto_refresh:
            try:
                cached[2].ensure_fresh()
            except Exception:
                pass
        return cached

    def now(self) -> datetime:
        return self._clock() if self._clock else datetime.now(self.tz)
