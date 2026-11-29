"""Places in the terminal: search, categories, gates and baggage belts."""
from __future__ import annotations

import math
from collections import Counter

from gateway.models import Place
from gateway.repositories import MapRepository
from gateway.services.routing import MAX_SNAP_PX, Graph

# Passenger words -> categories used in data/places.json
CATEGORY_ALIASES: dict[str, tuple[str, ...]] = {
    "cafe": ("cafe", "snack_bar", "restaurant"),
    "toilet": ("toilets",),
    "pharmacy": ("pharmacy",),
    "checkin": ("ticket_counter",),
    "security": ("security_control",),
    "passport": ("passport_control",),
    "gate": ("gate",),
    "info": ("information",),
    "atm": ("atm",),
    "exchange": ("currency_exchange",),
    "shop": ("souvenir_shop", "newsstand", "duty_free", "market"),
    "baggage": ("baggage_claim", "baggage_belt"),
    "lost_and_found": ("lost_and_found",),
    "taxi": ("taxi",),
    "bus": ("public_transport", "international_bus"),
    "car_rental": ("car_rental",),
    "lounge": ("lounge",),
    "smoking": ("smoking_area",),
    "elevator": ("elevator",),
    "stairs": ("stairs_or_escalator",),
    "escalator": ("stairs_or_escalator",),
    "lift": ("elevator",),
}


class PlaceService:
    def __init__(self, maps: MapRepository, graph: Graph):
        self._places = maps.places
        self._by_id = {p.id: p for p in self._places}
        self._graph = graph

    def all(self) -> list[Place]:
        return list(self._places)

    def get(self, place_id: str) -> Place | None:
        return self._by_id.get(place_id)

    def categories(self) -> list[dict]:
        counts = Counter(p.category for p in self._places)
        return [{"category": c, "count": n} for c, n in sorted(counts.items())]

    @staticmethod
    def expand(category: str) -> tuple[str, ...]:
        return CATEGORY_ALIASES.get(category, (category,))

    def search(self, category: str | None = None, query: str | None = None,
               floor_id: str | None = None, routable_only: bool = False) -> list[Place]:
        wanted = set(self.expand(category)) if category else None
        text = (query or "").strip().lower()
        result = []
        for place in self._places:
            if wanted and place.category not in wanted:
                continue
            if floor_id and place.floor_id != floor_id:
                continue
            if text and text not in place.name.lower() and text not in place.category:
                continue
            if routable_only and not self.is_routable(place):
                continue
            result.append(place)
        return result

    def is_routable(self, place: Place) -> bool:
        """A route may end (or start) here only at a mapped entrance node that has an enabled corridor.
        Places without one are listed and described, but never routed to: no line through walls."""
        if not (place.routable and self._graph.is_connected(place.entrance_node_id)):
            return False
        nx, ny = self._graph.point(place.entrance_node_id)       # "Invalid position": no node within 100 px
        return (self._graph.floor_of(place.entrance_node_id) == place.floor_id
                and math.hypot(nx - place.x, ny - place.y) <= MAX_SNAP_PX)

    def routable_in(self, category: str) -> list[Place]:
        return self.search(category=category, routable_only=True)

    def gates(self, schengen: bool | None = None) -> list[Place]:
        """Routable gates. Schengen gates are in zone *dep_sch, non-Schengen in *dep_non."""
        gates = sorted(self.routable_in("gate"), key=lambda p: int(p.number or 0))
        if schengen is None:
            return gates
        marker = "dep_sch" if schengen else "dep_non"
        return [g for g in gates if g.zone_id and g.zone_id.endswith(marker)]

    def belts(self) -> list[Place]:
        return self.search(category="baggage_belt", routable_only=True)
