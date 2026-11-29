"""Domain objects shared by every layer. They know nothing about files or HTTP."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    url: str | None = None
    checked: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Floor:
    id: str
    name: str
    level_index: int
    image: str
    width_px: int
    height_px: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Place:
    id: str
    floor_id: str
    name: str
    category: str
    x: float
    y: float
    zone_id: str | None
    entrance_node_id: str | None
    opening_hours: Any
    operational_status: str
    wheelchair_accessible: bool | None
    source_id: str | None
    notes: tuple[str, ...] = ()
    official_info_topic: str | None = None

    @property
    def routable(self) -> bool:
        return self.entrance_node_id is not None

    @property
    def number(self) -> str | None:
        """Gate or belt number taken from the name, e.g. 'Gate 5' -> '5'."""
        if self.category == "gate":
            return self.name.split()[1] if len(self.name.split()) > 1 else None
        return None

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Place":
        pos = raw.get("position") or {}
        return cls(
            id=raw["id"], floor_id=raw["floor_id"], name=raw["name"], category=raw["category"],
            x=pos.get("x"), y=pos.get("y"), zone_id=raw.get("zone_id"),
            entrance_node_id=raw.get("entrance_node_id"), opening_hours=raw.get("opening_hours"),
            operational_status=raw.get("operational_status", "unknown"),
            wheelchair_accessible=raw.get("wheelchair_accessible"), source_id=raw.get("source_id"),
            notes=tuple(raw.get("notes") or ()), official_info_topic=raw.get("official_info_topic"),
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["notes"] = list(self.notes)
        data["routable"] = self.routable
        return data


@dataclass
class Flight:
    flight_id: str
    type: str                      # "departure" | "arrival"
    airline: str
    origin: str
    destination: str
    country: str
    schengen: bool | None
    scheduled: datetime
    status: str
    delay_minutes: int
    gate: str | None = None        # "Gate 5" for departures
    gate_place_id: str | None = None
    belt: str | None = None        # baggage belt for arrivals
    belt_place_id: str | None = None
    boarding_start: datetime | None = None
    boarding_end: datetime | None = None
    simulated_fields: tuple[str, ...] = ()
    live_status: bool = False      # True when status comes from the airport's own board
    icao24: str | None = None
    other_airport_icao: str | None = None
    home_airport_icao: str | None = None
    home_airport_iata: str | None = None
    other_airport_iata: str | None = None
    origin_iata: str | None = None
    destination_iata: str | None = None
    origin_lat: float | None = None
    origin_lon: float | None = None
    destination_lat: float | None = None
    destination_lon: float | None = None
    duration_minutes: int | None = None

    @property
    def expected(self) -> datetime:
        from datetime import timedelta
        return self.scheduled + timedelta(minutes=self.delay_minutes)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Flight":
        def dt(value: str | None) -> datetime | None:
            return datetime.fromisoformat(value) if value else None
        return cls(
            flight_id=raw["flight_id"], type=raw["type"], airline=raw.get("airline", ""),
            origin=raw.get("origin", ""), destination=raw.get("destination", ""),
            country=raw.get("country", ""), schengen=raw.get("schengen"),
            scheduled=dt(raw["scheduled"]), status=raw.get("status", "unknown"),
            delay_minutes=int(raw.get("delay_minutes") or 0), gate=raw.get("gate"),
            gate_place_id=raw.get("gate_place_id"), belt=raw.get("belt"),
            belt_place_id=raw.get("belt_place_id"), boarding_start=dt(raw.get("boarding_start")),
            boarding_end=dt(raw.get("boarding_end")),
            simulated_fields=tuple(raw.get("simulated_fields") or ()),
            live_status=bool(raw.get("live_status")),
            icao24=raw.get("icao24"), other_airport_icao=raw.get("other_airport_icao"),
            home_airport_icao=raw.get("home_airport_icao"),
            home_airport_iata=raw.get("home_airport_iata"),
            other_airport_iata=raw.get("other_airport_iata"),
            origin_iata=raw.get("origin_iata"),
            destination_iata=raw.get("destination_iata"),
            origin_lat=raw.get("origin_lat"),
            origin_lon=raw.get("origin_lon"),
            destination_lat=raw.get("destination_lat"),
            destination_lon=raw.get("destination_lon"),
            duration_minutes=raw.get("duration_minutes"),
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key in ("scheduled", "boarding_start", "boarding_end"):
            value = getattr(self, key)
            data[key] = value.isoformat() if value else None
        data["expected"] = self.expected.isoformat()
        data["simulated_fields"] = list(self.simulated_fields)
        return data


@dataclass
class RouteLeg:
    floor_id: str
    node_ids: list[str]
    points: list[tuple[float, float]]
    cost: float
    instruction: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"floor_id": self.floor_id, "node_ids": self.node_ids,
                "points": [list(p) for p in self.points], "cost": round(self.cost, 1),
                "instruction": self.instruction}


@dataclass
class Route:
    destination: Place
    legs: list[RouteLeg]
    visited_places: list[Place] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    cost_unit: str = "schematic_pixel"

    @property
    def cost(self) -> float:
        return sum(leg.cost for leg in self.legs)

    @property
    def floors(self) -> list[str]:
        return list(dict.fromkeys(leg.floor_id for leg in self.legs))

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "place_id": self.destination.id,
            "destination": self.destination.to_dict(),
            "visited_places": [p.to_dict() for p in self.visited_places],
            "legs": [leg.to_dict() for leg in self.legs],
            "floors": self.floors,
            "cost": round(self.cost, 1),
            "cost_unit": self.cost_unit,
            # Map is a perspective schematic with no metric scale, so no honest walking time exists.
            "walk_minutes": None,
            "verified": False,
            "warnings": self.warnings,
        }


@dataclass(frozen=True)
class InfoTopic:
    id: str
    title: str
    text: str
    keywords: tuple[str, ...]
    source_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "text": self.text,
                "source_ids": list(self.source_ids)}
