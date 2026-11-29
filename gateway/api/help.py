"""Help desk: a passenger asks for an airport staff member, staff see and handle the requests.

Passenger:  GET /api/help/reasons -> POST /api/help -> GET /api/help/{id} (poll) -> POST /api/help/{id}/cancel
Staff:      /staff page -> GET /api/help -> POST /api/help/{id}/status {"status": "accepted" | "done"}

Requests live in memory and are also written to data/help_requests.json, so a server restart keeps them.
"""
from __future__ import annotations

import json
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

# id -> (title, hint for staff, urgent)
REASONS: dict[str, tuple[str, str, bool]] = {
    "mobility": ("Wheelchair / reduced mobility", "Needs assistance to move (PRM)", True),
    "medical": ("I feel unwell", "Possible medical problem: check the passenger now", True),
    "lost": ("I'm lost / can't find my gate", "Needs to be guided", False),
    "missed_flight": ("Missed or cancelled flight", "Rebooking or airline desk", False),
    "baggage": ("Baggage problem", "Lost, damaged or delayed baggage", False),
    "child": ("Travelling with a child / child alone", "Family or unaccompanied minor", True),
    "language": ("I need a translator", "Language assistance", False),
    "other": ("Other", "See the passenger's note", False),
}

OPEN = ("new", "accepted")
Status = Literal["new", "accepted", "done", "cancelled"]


@dataclass
class HelpRequest:
    id: str
    reason: str
    note: str
    created_at: str
    status: str = "new"
    flight_id: Optional[str] = None
    flight_code: Optional[str] = None
    place_id: Optional[str] = None
    floor_id: Optional[str] = None
    x: Optional[float] = None
    y: Optional[float] = None
    location_text: str = "Location not given"
    staff: Optional[str] = None
    updated_at: Optional[str] = None
    history: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        title, hint, urgent = REASONS.get(self.reason, REASONS["other"])
        return {**asdict(self), "reason_title": title, "staff_hint": hint, "urgent": urgent}


class HelpDesk:
    def __init__(self, path: Path | None, now: Callable[[], datetime], place_name: Callable[[str], str | None],
                 floor_name: Callable[[str], str | None]):
        self._path = path
        self._now = now
        self._place_name = place_name
        self._floor_name = floor_name
        self._lock = threading.Lock()
        self._items: dict[str, HelpRequest] = {}
        self._load()

    # -------------------------------------------------------------- passenger
    def create(self, reason: str, note: str = "", flight_id: str | None = None, flight_code: str | None = None,
               place_id: str | None = None, floor_id: str | None = None,
               x: float | None = None, y: float | None = None) -> HelpRequest:
        if reason not in REASONS:
            raise ValueError(f"Unknown reason '{reason}'. Use one of: {', '.join(REASONS)}")
        now = self._stamp()
        req = HelpRequest(id=uuid.uuid4().hex[:6].upper(), reason=reason, note=note.strip()[:500],
                          created_at=now, flight_id=flight_id, flight_code=flight_code,
                          place_id=place_id, floor_id=floor_id, x=x, y=y,
                          location_text=self._describe_location(place_id, floor_id, x, y))
        req.history.append({"at": now, "status": "new"})
        with self._lock:
            self._items[req.id] = req
            self._save()
        return req

    def get(self, req_id: str) -> HelpRequest | None:
        return self._items.get(req_id.upper())

    # -------------------------------------------------------------- staff
    def list(self, only_open: bool = True) -> list[HelpRequest]:
        items = [r for r in self._items.values() if not only_open or r.status in OPEN]
        # urgent first, then oldest first (who waits longest is served first)
        return sorted(items, key=lambda r: (not REASONS.get(r.reason, REASONS["other"])[2], r.created_at))

    def set_status(self, req_id: str, status: Status, staff: str | None = None) -> HelpRequest:
        req = self.get(req_id)
        if req is None:
            raise KeyError(req_id)
        if req.status in ("done", "cancelled"):
            raise ValueError(f"Request {req.id} is already {req.status}")
        now = self._stamp()
        req.status, req.updated_at = status, now
        if staff:
            req.staff = staff.strip()[:60]
        req.history.append({"at": now, "status": status})
        with self._lock:
            self._save()
        return req

    # -------------------------------------------------------------- helpers
    def _describe_location(self, place_id, floor_id, x, y) -> str:
        if place_id and (name := self._place_name(place_id)):
            floor = self._floor_name(place_id.split(":")[0]) if ":" in place_id else None
            return f"{name}" + (f" ({floor})" if floor else "")
        if floor_id and x is not None and y is not None:
            return f"Point on the map: {self._floor_name(floor_id) or floor_id}, x={round(x)}, y={round(y)}"
        return "Location not given"

    def _stamp(self) -> str:
        return self._now().isoformat(timespec="seconds")

    def _load(self) -> None:
        if not self._path or not self._path.exists():
            return
        try:
            for raw in json.loads(self._path.read_text(encoding="utf-8")):
                req = HelpRequest(**raw)
                self._items[req.id] = req
        except (OSError, ValueError, TypeError):
            pass  # a broken file must not stop the server; it is rewritten on the next request

    def _save(self) -> None:
        if not self._path:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            data = [asdict(r) for r in sorted(self._items.values(), key=lambda r: r.created_at)][-500:]
            self._path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass


# ------------------------------------------------------------------ HTTP
router = APIRouter(prefix="/api/help", tags=["help"])


class CreateHelp(BaseModel):
    model_config = ConfigDict(extra="ignore")
    reason: str
    note: str = Field("", max_length=500)
    flight_id: Optional[str] = None
    flight_code: Optional[str] = None
    place_id: Optional[str] = None
    floor_id: Optional[str] = None
    x: Optional[float] = None
    y: Optional[float] = None


class SetStatus(BaseModel):
    status: Literal["accepted", "done"]
    staff: Optional[str] = Field(None, max_length=60)


def _desk(request: Request) -> HelpDesk:
    return request.app.state.container.help


def _missing(req_id: str) -> HTTPException:
    return HTTPException(404, detail={"code": "not_found", "message": f"Help request {req_id} not found"})


@router.get("/reasons")
def reasons() -> list[dict[str, Any]]:
    return [{"id": k, "title": t, "urgent": u} for k, (t, _, u) in REASONS.items()]


@router.post("", status_code=201)
def create(body: CreateHelp, request: Request) -> dict[str, Any]:
    try:
        return _desk(request).create(**body.model_dump()).to_dict()
    except ValueError as e:
        raise HTTPException(422, detail={"code": "invalid_reason", "message": str(e)}) from e


@router.get("")
def list_requests(request: Request, all: bool = False) -> list[dict[str, Any]]:
    return [r.to_dict() for r in _desk(request).list(only_open=not all)]


@router.get("/{req_id}")
def get_request(req_id: str, request: Request) -> dict[str, Any]:
    req = _desk(request).get(req_id)
    if req is None:
        raise _missing(req_id)
    return req.to_dict()


@router.post("/{req_id}/cancel")
def cancel(req_id: str, request: Request) -> dict[str, Any]:
    return _change(request, req_id, "cancelled", None)


@router.post("/{req_id}/status")
def set_status(req_id: str, body: SetStatus, request: Request) -> dict[str, Any]:
    return _change(request, req_id, body.status, body.staff)


def _change(request: Request, req_id: str, status: str, staff: str | None) -> dict[str, Any]:
    try:
        return _desk(request).set_status(req_id, status, staff).to_dict()  # type: ignore[arg-type]
    except KeyError:
        raise _missing(req_id) from None
    except ValueError as e:
        raise HTTPException(409, detail={"code": "closed", "message": str(e)}) from e
