"""HTTP endpoints. Handlers only translate HTTP <-> services; no business logic here."""
from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from gateway.agent import AgentError
from gateway.api.container import Container
from gateway.ingest.airports import list_profiles
from gateway.ingest.bts_board import BtsBoardError
from gateway.ingest.opensky import OpenSkyError
from gateway.services import RouteNotFound, RouteRequest

router = APIRouter(prefix="/api")

AGENT_ERROR_STATUS = {"invalid_message": 422, "llm_unavailable": 503, "llm_timeout": 504,
                      "agent_timeout": 504, "invalid_response": 502}


def app_container(request: Request) -> Container:
    return request.app.state.container


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": f"{what} not found"})


# ------------------------------------------------------------------ airport & map
@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    """Server, flight data and AI status. llm_ready=false means the chat will not answer."""
    c = app_container(request)
    llm = await c.llm_health.check()
    meta = c.flights.meta()
    return {"status": "ok", "airport": c.airport.icao, "now": c.now().isoformat(timespec="minutes"),
            "flights": len(c.flights.all()), "flights_source": meta.get("source"),
            "flights_generated_at": meta.get("generated_at"),
            "model": c.llm.name, "llm_ready": llm["ready"], "llm": llm}


@router.get("/airport")
def airport(request: Request) -> dict[str, Any]:
    c = app_container(request)
    a = c.maps.airport
    return {"airport": a["airport"], "dataset_status": a["dataset_status"], "limitations": a["limitations"],
            "floors": [{**f.to_dict(), "image_url": f"/api/floors/{f.id}/image"} for f in c.maps.floors],
            "source": c.maps.map_source().to_dict()}


@router.get("/floors/{floor_id}/image")
def floor_image(floor_id: str, request: Request) -> FileResponse:
    path = app_container(request).maps.floor_image_path(floor_id)
    if path is None or not path.is_file():
        raise not_found("Floor")
    return FileResponse(path, media_type="image/png")


@router.get("/places")
def places(request: Request, category: Optional[str] = None, q: Optional[str] = None,
           floor: Optional[str] = None, routable: bool = False) -> list[dict[str, Any]]:
    c = app_container(request)
    return [{**p.to_dict(), "routable": c.places.is_routable(p)}
            for p in c.places.search(category=category, query=q, floor_id=floor, routable_only=routable)]


@router.get("/places/categories")
def categories(request: Request) -> list[dict[str, Any]]:
    return app_container(request).places.categories()


@router.get("/places/{place_id}")
def place(place_id: str, request: Request) -> dict[str, Any]:
    c = app_container(request)
    found = c.places.get(place_id)
    if found is None:
        raise not_found("Place")
    return {**found.to_dict(), "routable": c.places.is_routable(found)}


@router.get("/route")
def route(request: Request,
          to: Optional[str] = Query(None, description="Destination place id"),
          to_category: Optional[str] = Query(None, description="Nearest place of a category, e.g. toilet"),
          from_place: Optional[str] = None, floor: Optional[str] = None,
          x: Optional[float] = None, y: Optional[float] = None,
          via: str = Query("", description="Comma-separated categories to pass on the way, e.g. cafe,toilet"),
          accessible: bool = False) -> dict[str, Any]:
    c = app_container(request)
    req = RouteRequest(to_place_id=to, to_category=to_category, from_place_id=from_place, floor_id=floor,
                       x=x, y=y, via=[v for v in via.split(",") if v], accessible=accessible)
    try:
        result = c.planner.plan(req).to_dict()
    except KeyError as exc:
        raise HTTPException(404, {"code": "not_found", "message": str(exc).strip("'\"")}) from None
    except ValueError as exc:
        raise HTTPException(422, {"code": "invalid_request", "message": str(exc)}) from None
    except RouteNotFound as exc:
        raise HTTPException(409, {"code": "route_not_found", "message": str(exc)}) from None
    result["sources"] = c.sources.resolve([c.maps.map_source().id])
    return result


# ------------------------------------------------------------------------ flights
def _resolve_board(c: Container, airport: Optional[str], auto_refresh: bool = True):
    try:
        return c.board_for(airport, auto_refresh=auto_refresh)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from None


@router.get("/airports")
def airports(request: Request) -> list[dict[str, Any]]:
    c = app_container(request)
    return [
        {
            "icao": p.icao,
            "iata": p.iata,
            "city": p.city,
            "name": p.name,
            "timezone": p.timezone,
            "lat": p.lat,
            "lon": p.lon,
            "is_default": p.icao == c.airport.icao,
        }
        for p in list_profiles()
    ]


@router.get("/flights")
def flights(request: Request,
            airport: Optional[str] = Query(None, description="ICAO or IATA airport code, e.g. LZIB, EKCH, LOWW, LGAV"),
            type: Optional[Literal["departure", "arrival"]] = None,
            status: Optional[str] = None, airline: Optional[str] = None, city: Optional[str] = None,
            country: Optional[str] = None, gate: Optional[str] = None, q: Optional[str] = None) -> list[dict[str, Any]]:
    c = app_container(request)
    _, service, _ = _resolve_board(c, airport)
    return [f.to_dict() for f in service.search(type=type, status=status, airline=airline, city=city,
                                                country=country, gate=gate, q=q)]


@router.get("/flights/stats")
def flight_stats(request: Request,
                 airport: Optional[str] = Query(None, description="ICAO or IATA airport code")) -> dict[str, Any]:
    _, service, _ = _resolve_board(app_container(request), airport)
    return service.stats()


@router.post("/flights/refresh")
def refresh_flights(request: Request,
                    airport: Optional[str] = Query(None, description="ICAO or IATA airport code"),
                    source: Literal["auto", "opensky", "sample", "bts"] = "auto") -> dict[str, Any]:
    _, _, updater = _resolve_board(app_container(request), airport, auto_refresh=False)
    try:
        return updater.update(source)
    except OpenSkyError as exc:
        raise HTTPException(502, {"code": "opensky_failed", "message": str(exc)}) from None
    except BtsBoardError as exc:
        raise HTTPException(502, {"code": "bts_board_failed", "message": str(exc)}) from None


@router.get("/opensky/state/{icao24}")
def opensky_live_state(icao24: str, request: Request) -> dict[str, Any]:
    c = app_container(request)
    try:
        state = c.flight_updater.client.fetch_live_state(icao24)
    except OpenSkyError as exc:
        raise HTTPException(502, {"code": "opensky_failed", "message": str(exc)}) from None
    if state is None:
        raise not_found("Live aircraft state")
    return state


@router.get("/flights/{flight_id}")
def flight(flight_id: str, request: Request,
           airport: Optional[str] = Query(None, description="ICAO or IATA airport code")) -> dict[str, Any]:
    c = app_container(request)
    _, service, _ = _resolve_board(c, airport)
    found = service.get(flight_id)
    if found is None:
        raise not_found("Flight")
    card = service.card(found)
    card["sources"] = c.sources.resolve(["opensky"])
    return card


# --------------------------------------------------------------------------- info
@router.get("/info")
def info_topics(request: Request) -> list[dict[str, Any]]:
    c = app_container(request)
    return [{**t.to_dict(), "sources": c.sources.resolve(list(t.source_ids))} for t in c.info.all()]


@router.get("/info/{topic_id}")
def info_topic(topic_id: str, request: Request) -> dict[str, Any]:
    c = app_container(request)
    topic = c.info.get(topic_id)
    if topic is None:
        raise not_found("Topic")
    return {**topic.to_dict(), "sources": c.sources.resolve(list(topic.source_ids))}


# --------------------------------------------------------------------------- chat
@router.get("/llm/providers")
def llm_providers(request: Request) -> dict[str, Any]:
    return app_container(request).llm_providers()


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000,
                         validation_alias=AliasChoices("message", "user_message"))
    context: dict[str, Any] = Field(default_factory=dict,
                                    validation_alias=AliasChoices("context", "user_context"))
    ai_provider: Optional[str] = Field(default=None,
                                       validation_alias=AliasChoices("ai_provider", "provider", "model"))


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> dict[str, Any]:
    try:
        return await app_container(request).agent_for(body.ai_provider).handle(body.message, body.context)
    except AgentError as exc:
        status = AGENT_ERROR_STATUS.get(exc.code, 500)
        raise HTTPException(status, {"code": exc.code, "message": str(exc)}) from None
