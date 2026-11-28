"""FastAPI application: API under /api, the web app under /."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gateway.agent import LLMClient
from gateway.api.container import Container
from gateway.api.routes import router
from gateway.config import Settings

log = logging.getLogger("gateway")


def create_app(settings: Settings | None = None, llm: LLMClient | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    container = Container(settings, llm=llm)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.refresh_flights_on_start:
            try:
                result = container.flight_updater.ensure_fresh()
                if result:
                    log.info("Flights refreshed from %s: %s flights", result["source"], result["flights"])
            except Exception:  # noqa: BLE001 - never block start-up on flight data
                log.exception("Could not refresh flights; serving the existing file")
        yield
        await container.llm.close()

    app = FastAPI(title="Gateway — Ask the Airport", version="1.0.0", lifespan=lifespan,
                  description="Passenger assistant for Bratislava Airport: flights, places, routes and an AI chat.")
    app.state.container = container
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)
    app.mount("/static", StaticFiles(directory=settings.web_dir), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(settings.web_dir / "index.html")

    return app
