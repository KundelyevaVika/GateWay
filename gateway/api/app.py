"""FastAPI application: API under /api, the web app under /."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gateway.agent import LLMClient
from gateway.api.container import Container
from gateway.api.help import router as help_router
from gateway.api.routes import router
from gateway.ingest.opensky import OpenSkyError
from gateway.config import Settings

log = logging.getLogger("gateway")


def create_app(settings: Settings | None = None, llm: LLMClient | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    container = Container(settings, llm=llm)

    def refresh_flights(always: bool = False) -> None:
        """always=True on start-up: every server restart downloads the flights again
        (flights that have not landed yet are kept, see FlightUpdater.carry_over)."""
        try:
            updater = container.flight_updater
            result = updater.update("auto") if always else updater.ensure_fresh()
            if result:
                log.info("Flights refreshed from %s: %s flights (%s kept from before)",
                         result["source"], result["flights"], result.get("carried_over", 0))
                for warning in result["warnings"]:
                    log.warning(warning)
        except OpenSkyError as exc:
            log.warning("No flight data: %s", exc)
        except Exception:  # noqa: BLE001 - never stop the server because of flight data
            log.exception("Could not refresh flights; serving the existing file")

    async def keep_board_fresh() -> None:
        while True:
            await asyncio.sleep(settings.bts_refresh_minutes * 60)
            await asyncio.to_thread(refresh_flights)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        background = None
        if settings.refresh_flights_on_start:
            await asyncio.to_thread(refresh_flights, True)
            if settings.use_bts_board:
                background = asyncio.create_task(keep_board_fresh())
        llm = await container.llm_health.check()
        if not llm["ready"]:
            log.warning("AI chat is not ready (%s). %s", llm["reason"], llm.get("hint", ""))
        yield
        if background:
            background.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await background
        await container.llm.close()

    app = FastAPI(title="Gateway — Ask the Airport", version="1.0.0", lifespan=lifespan,
                  description="Passenger assistant for Bratislava Airport: flights, places, routes and an AI chat.")
    app.state.container = container
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)
    app.include_router(help_router)
    app.mount("/static", StaticFiles(directory=settings.web_dir), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(settings.web_dir / "index.html")

    @app.get("/staff", include_in_schema=False)
    def staff() -> FileResponse:
        """Screen for airport staff: open help requests from passengers."""
        return FileResponse(settings.web_dir / "staff.html")

    return app
