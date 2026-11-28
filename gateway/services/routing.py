"""Walking routes through the terminal.

Graph       - the walking network from data/graph.json.
PathFinder  - Dijkstra from several start nodes to several goal nodes.
RoutePlanner- builds a passenger route: start -> optional stops (cafe, toilet...) -> destination,
              including changes of floor through lifts or escalators.

Honesty rules baked in (see data/airport.json "limitations"):
* edges the data team disabled as "not established" may be used, but cost 3x more and every
  one used adds its review reason to route.warnings;
* lift/escalator pairing between floors is not verified, so a floor change always adds a warning;
* the map has no metric scale, so routes carry a schematic cost, never minutes or metres.
"""
from __future__ import annotations

import heapq
import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Iterable

from gateway.models import Place, Route, RouteLeg

if TYPE_CHECKING:
    from gateway.services.places import PlaceService

CONNECTOR_KINDS = ("elevator", "stairs_or_escalator")
FLOOR_CHANGE_COST = 400.0  # prefer a place on the same floor unless the other floor is much closer
CROSS_FLOOR_WARNING = ("Floor change: which lift or escalator connects to which on the other floor "
                       "is not verified in the map data.")


class RouteNotFound(Exception):
    """No walkable path exists in the current map data."""


@dataclass
class Path:
    node_ids: list[str]
    cost: float
    warnings: list[str] = field(default_factory=list)


class Graph:
    def __init__(self, raw: dict[str, Any]):
        self.nodes: dict[str, dict[str, Any]] = {n["id"]: n for n in raw["nodes"]}
        self.cost_unit: str = raw.get("cost_unit", "schematic_pixel")
        self.vertical_connectors: list[dict[str, Any]] = raw.get("vertical_connectors", [])
        self._adjacency: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
        for edge in raw["edges"]:
            self._adjacency[edge["from"]].append((edge["to"], edge))
            if edge.get("bidirectional"):
                self._adjacency[edge["to"]].append((edge["from"], edge))

    def neighbors(self, node_id: str, include_disabled: bool) -> Iterable[tuple[str, dict[str, Any]]]:
        for neighbor, edge in self._adjacency.get(node_id, ()):
            if include_disabled or edge.get("enabled", True):
                yield neighbor, edge

    def is_connected(self, node_id: str | None) -> bool:
        """True if the node has at least one enabled edge."""
        return bool(node_id) and any(True for _ in self.neighbors(node_id, include_disabled=False))

    def point(self, node_id: str) -> tuple[float, float]:
        node = self.nodes[node_id]
        return float(node["x"]), float(node["y"])

    def floor_of(self, node_id: str) -> str:
        return self.nodes[node_id]["floor_id"]

    def nearest_nodes(self, floor_id: str, x: float, y: float, limit: int = 8) -> list[tuple[str, float]]:
        candidates = [
            (node_id, math.hypot(node["x"] - x, node["y"] - y))
            for node_id, node in self.nodes.items()
            if node["floor_id"] == floor_id and self.is_connected(node_id)
        ]
        candidates.sort(key=lambda item: item[1])
        return candidates[:limit]

    def connector_landings(self, floor_id: str, kind: str) -> list[str]:
        return [c["landing_node_id"] for c in self.vertical_connectors
                if c["floor_id"] == floor_id and c["kind"] == kind
                and self.is_connected(c.get("landing_node_id"))]


class PathFinder:
    UNVERIFIED_PENALTY = 3.0

    def __init__(self, graph: Graph, allow_unverified: bool = True):
        self.graph = graph
        self.allow_unverified = allow_unverified

    def shortest(self, starts: dict[str, float], goals: set[str]) -> Path | None:
        """Cheapest path from any start node (with its initial cost) to any goal node."""
        if not starts or not goals:
            return None
        best: dict[str, float] = {}
        previous: dict[str, tuple[str, dict[str, Any]] | None] = {}
        heap: list[tuple[float, str]] = []
        for node_id, initial in starts.items():
            best[node_id] = initial
            previous[node_id] = None
            heapq.heappush(heap, (initial, node_id))
        while heap:
            cost, node_id = heapq.heappop(heap)
            if cost > best.get(node_id, math.inf):
                continue
            if node_id in goals:
                return self._build(node_id, previous, starts)
            for neighbor, edge in self.graph.neighbors(node_id, self.allow_unverified):
                weight = float(edge.get("cost", 1.0))
                if not edge.get("enabled", True):
                    weight *= self.UNVERIFIED_PENALTY
                new_cost = cost + weight
                if new_cost < best.get(neighbor, math.inf):
                    best[neighbor] = new_cost
                    previous[neighbor] = (node_id, edge)
                    heapq.heappush(heap, (new_cost, neighbor))
        return None

    @staticmethod
    def _build(goal: str, previous: dict, starts: dict[str, float]) -> Path:
        nodes, warnings, cost = [goal], [], 0.0
        current = goal
        while previous.get(current) is not None:
            parent, edge = previous[current]
            cost += float(edge.get("cost", 1.0))
            if not edge.get("enabled", True) and edge.get("review_reason"):
                warnings.append(edge["review_reason"])
            nodes.append(parent)
            current = parent
        cost += starts.get(current, 0.0)
        nodes.reverse()
        warnings.reverse()
        return Path(node_ids=nodes, cost=cost, warnings=warnings)


@dataclass
class RouteRequest:
    to_place_id: str | None = None
    to_category: str | None = None
    from_place_id: str | None = None
    floor_id: str | None = None
    x: float | None = None
    y: float | None = None
    via: list[str] = field(default_factory=list)
    accessible: bool = False


class RoutePlanner:
    def __init__(self, graph: Graph, places: "PlaceService"):
        self.graph = graph
        self.places = places
        self.finder = PathFinder(graph)
        self._connector_names = {p.entrance_node_id: p.name for p in places.all()
                                 if p.category in CONNECTOR_KINDS and p.entrance_node_id}

    # ------------------------------------------------------------------ public
    def plan(self, request: RouteRequest) -> Route:
        floor_id, starts = self._resolve_start(request)
        legs: list[RouteLeg] = []
        visited: list[Place] = []
        warnings: list[str] = []

        for category in request.via:
            candidates = self.places.routable_in(category)
            found = self._best_segment(floor_id, starts, candidates, request.accessible)
            if found is None:
                warnings.append(f"No reachable '{category}' on the way; stop skipped.")
                continue
            place, seg_legs, seg_warnings = found
            legs += seg_legs
            warnings += seg_warnings
            visited.append(place)
            floor_id, starts = place.floor_id, {place.entrance_node_id: 0.0}

        if request.to_place_id:
            destination = self.places.get(request.to_place_id)
            if destination is None:
                raise KeyError(f"Unknown place '{request.to_place_id}'")
            if not destination.routable:
                raise RouteNotFound(f"'{destination.name}' has no mapped entrance yet, so it cannot be routed to.")
            targets = [destination]
        elif request.to_category:
            targets = self.places.routable_in(request.to_category)
            if not targets:
                raise RouteNotFound(f"No routable place of category '{request.to_category}'.")
        else:
            raise ValueError("A destination place or category is required")

        found = self._best_segment(floor_id, starts, targets, request.accessible)
        if found is None:
            raise RouteNotFound("No walkable path in the current map data. Part of the terminal plan is not "
                                "connected yet; ask staff or follow airport signs.")
        destination, seg_legs, seg_warnings = found
        legs += seg_legs
        warnings += seg_warnings
        if request.accessible:
            warnings.append("Step-free status of corridors is not recorded in the map; only lifts are used for floor changes.")
        return Route(destination=destination, legs=legs, visited_places=visited,
                     warnings=list(dict.fromkeys(warnings)), cost_unit=self.graph.cost_unit)

    # ----------------------------------------------------------------- helpers
    def _resolve_start(self, request: RouteRequest) -> tuple[str, dict[str, float]]:
        if request.from_place_id:
            place = self.places.get(request.from_place_id)
            if place is None:
                raise KeyError(f"Unknown start place '{request.from_place_id}'")
            if place.routable and self.graph.is_connected(place.entrance_node_id):
                return place.floor_id, {place.entrance_node_id: 0.0}
            floor_id, x, y = place.floor_id, place.x, place.y
        elif request.floor_id is not None and request.x is not None and request.y is not None:
            floor_id, x, y = request.floor_id, request.x, request.y
        else:
            raise ValueError("A start place or a start point (floor, x, y) is required")
        nearest = self.graph.nearest_nodes(floor_id, x, y)
        if not nearest:
            raise RouteNotFound(f"No walkable nodes on floor {floor_id}")
        return floor_id, dict(nearest)

    def _best_segment(self, floor_id: str, starts: dict[str, float], targets: list[Place],
                      accessible: bool) -> tuple[Place, list[RouteLeg], list[str]] | None:
        best: tuple[float, Place, list[RouteLeg], list[str]] | None = None
        by_floor: dict[str, list[Place]] = defaultdict(list)
        for place in targets:
            by_floor[place.floor_id].append(place)
        for target_floor, places in by_floor.items():
            goals = {p.entrance_node_id: p for p in places}
            if target_floor == floor_id:
                path = self.finder.shortest(starts, set(goals))
                if path is None:
                    continue
                place = goals[path.node_ids[-1]]
                legs = [self._leg(path, {"action": "walk_to", "target": place.name, "then_floor": None})]
                option = (path.cost, place, legs, path.warnings)
            else:
                option = self._cross_floor(floor_id, starts, target_floor, goals, accessible)
                if option is None:
                    continue
            if best is None or option[0] < best[0]:
                best = option
        return None if best is None else best[1:]

    def _cross_floor(self, floor_id, starts, target_floor, goals, accessible):
        best = None
        for kind in (("elevator",) if accessible else CONNECTOR_KINDS):
            up = self.graph.connector_landings(floor_id, kind)
            down = self.graph.connector_landings(target_floor, kind)
            first = self.finder.shortest(starts, set(up))
            second = self.finder.shortest({node: 0.0 for node in down}, set(goals))
            if first is None or second is None:
                continue
            cost = first.cost + second.cost
            if best is None or cost + FLOOR_CHANGE_COST < best[0]:
                place = goals[second.node_ids[-1]]
                legs = [
                    self._leg(first, {"action": "walk_to", "target": self._connector_names.get(first.node_ids[-1], kind),
                                      "connector": kind, "then_floor": target_floor}),
                    self._leg(second, {"action": "walk_to", "target": place.name, "then_floor": None,
                                       "arrive_by": kind,
                                       "from_connector": self._connector_names.get(second.node_ids[0], kind)}),
                ]
                best = (cost + FLOOR_CHANGE_COST, place, legs,
                        first.warnings + second.warnings + [CROSS_FLOOR_WARNING])
        return best

    def _leg(self, path: Path, instruction: dict[str, Any]) -> RouteLeg:
        return RouteLeg(floor_id=self.graph.floor_of(path.node_ids[0]), node_ids=path.node_ids,
                        points=[self.graph.point(n) for n in path.node_ids], cost=path.cost,
                        instruction=instruction)

