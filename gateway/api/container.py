"""Builds every object once and wires them together (simple dependency injection)."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from gateway.agent import ChatAgent, LLMClient, OllamaClient, ToolRegistry
from gateway.agent.grounding import Grounder
from gateway.agent.tools import FindPlacesTool, GetFlightTool, GetInfoTool, GetRouteTool, SearchFlightsTool
from gateway.api.llm_health import AlwaysReady, LLMHealthCheck
from gateway.config import Settings
from gateway.ingest.bts_board import BtsBoardClient
from gateway.ingest.converter import FlightConverter
from gateway.ingest.opensky import OpenSkyClient
from gateway.ingest.updater import FlightUpdater
from gateway.repositories import FlightRepository, InfoRepository, MapRepository
from gateway.services import FlightService, Graph, InfoService, PlaceService, RoutePlanner, SourceCatalog
from gateway.services.info import OPENSKY_SOURCE


class Container:
    def __init__(self, settings: Settings, llm: LLMClient | None = None):
        self.settings = settings
        self.tz = ZoneInfo(settings.timezone)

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
            converter=FlightConverter(self.places, self.tz),
            client=OpenSkyClient(settings.opensky_credentials),
            sample_path=settings.opensky_sample_file,
            clock=self.now,
            board=BtsBoardClient() if settings.use_bts_board else None,
            board_refresh_minutes=settings.bts_refresh_minutes,
        )

        # assistant
        self.llm = llm or OllamaClient(settings.ollama_url, settings.ollama_model, settings.llm_timeout_s)
        self.llm_health = (LLMHealthCheck(settings.ollama_url, settings.ollama_model)
                           if isinstance(self.llm, OllamaClient) else AlwaysReady())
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

    def now(self) -> datetime:
        return datetime.now(self.tz)
