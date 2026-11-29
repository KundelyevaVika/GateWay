"""Walking routes through the terminal.

Graph       - the walking network from data/graph.json.
PathFinder  - Dijkstra from several start nodes to several goal nodes.
RoutePlanner- builds a passenger route: start -> optional stops (cafe, toilet...) -> destination,
              including changes of floor through lifts or escalators.

Honesty rules baked in (see data/airport.json "limitations"):
* NO WALL-WALKING: edges flagged "passes_through_wall" in graph.json are never used, whatever the
  profile; other disabled edges (passport / customs / security crossings) cost 3x and add a warning; a place without a mapped entrance is not routed to (no straight
  "snap to the nearest corridor" line is ever drawn across the plan), and a start point on the map
  picks the nearest corridor node within 100 px (else "Invalid position") and draws that short stretch;
* lift/escalator pairing comes from vertical_connectors[].connects_to (or connection_group_id); while a
  floor has no pairing filled in, any connector is tried and the floor change adds a warning;
* walking time exists only when every edge of the route has length_m; otherwise it stays None;
* with accessible=True edges marked wheelchair_accessible: false are never used.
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

ACCESSIBLE_CONNECTOR_KINDS = ("elevator", "ramp")      # the only ways a wheelchair may change floors
UNSUITABLE_FOR_WHEELCHAIR = ("stairs_or_escalator",)
CONNECTOR_KINDS = ACCESSIBLE_CONNECTOR_KINDS + ("stairs_or_escalator",)
MAX_SNAP_PX = 100.0        # no graph node within this radius of a point -> "Invalid position" (schematic pixels)
INVALID_POSITION = "Invalid position: no graph node within {radius:.0f} px of {what}."
FLOOR_CHANGE_COST = 400.0  # prefer a place on the same floor unless the other floor is much closer
SNAPPED_START_WARNING = "The start is not on a mapped corridor: the route begins at the nearest corridor point."
ACCESS_UNKNOWN_WARNING = "Step-free status of some corridors on this route is not recorded in the map."
CROSS_FLOOR_WARNING = ("Floor change: which lift or escalator connects to which on the other floor "
                       "is not verified in the map data.")


class RouteNotFound(Exception):
    """No walkable path exists in the current map data."""


@dataclass
class Path:
    node_ids: list[str]
    cost: float
    warnings: list[str] = field(default_factory=list)
    length_m: float | None = None  # None if any edge (or the start offset) has no metric length


class Graph:
    def __init__(self, raw: dict[str, Any]):
        self.nodes: dict[str, dict[str, Any]] = {n["id"]: n for n in raw["nodes"]}
        self.cost_unit: str = raw.get("cost_unit", "schematic_pixel")
        self.vertical_connectors: list[dict[str, Any]] = raw.get("vertical_connectors", [])
        self._connector_group = self._group_connectors(self.vertical_connectors)
        self._adjacency: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
        for edge in raw["edges"]:
            self._adjacency[edge["from"]].append((edge["to"], edge))
            if edge.get("bidirectional"):
                self._adjacency[edge["to"]].append((edge["from"], edge))

    def neighbors(self, node_id: str, include_disabled: bool) -> Iterable[tuple[str, dict[str, Any]]]:
        for neighbor, edge in self._adjacency.get(node_id, ()):
            if edge.get("passes_through_wall"):      # a passage through a wall: never walkable, even "unverified"
                continue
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

    def nearest_nodes(self, floor_id: str, x: float, y: float, limit: int = 8,
                      max_dist: float = MAX_SNAP_PX) -> list[tuple[str, float]]:
        candidates = [
            (node_id, math.hypot(node["x"] - x, node["y"] - y))
            for node_id, node in self.nodes.items()
            if node["floor_id"] == floor_id and self.is_connected(node_id)
            and math.hypot(node["x"] - x, node["y"] - y) <= max_dist
        ]
        candidates.sort(key=lambda item: item[1])
        return candidates[:limit]

    @staticmethod
    def _group_connectors(connectors: list[dict[str, Any]]) -> dict[str, str]:
        """Union connectors linked by connects_to or a shared connection_group_id -> {connector id: group}."""
        parent = {c["id"]: c["id"] for c in connectors}

        def find(a: str) -> str:
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a: str, b: str) -> None:
            if a in parent and b in parent:
                parent[find(a)] = find(b)

        by_group: dict[str, str] = {}
        for c in connectors:
            for other in c.get("connects_to") or ():
                union(c["id"], other)
            group = c.get("connection_group_id")
            if group:
                union(c["id"], by_group.setdefault(group, c["id"]))
        return {cid: find(cid) for cid in parent}

    def _usable(self, connector: dict[str, Any], accessible: bool) -> bool:
        if not self.is_connected(connector.get("landing_node_id")):
            return False
        return not (accessible and connector.get("wheelchair_accessible") is False)

    def connector_landings(self, floor_id: str, kind: str, accessible: bool = False) -> list[str]:
        return [c["landing_node_id"] for c in self.vertical_connectors
                if c["floor_id"] == floor_id and c["kind"] == kind and self._usable(c, accessible)]

    def connector_pairs(self, floor_id: str, target_floor: str, kind: str,
                        accessible: bool = False) -> list[tuple[str, str]]:
        """(landing here, landing there) pairs that are known to be the same shaft or staircase.

        Empty when the data has no pairing for these floors yet (connects_to not filled in)."""
        pairs = []
        for here in self.vertical_connectors:
            if here["floor_id"] != floor_id or here["kind"] != kind or not self._usable(here, accessible):
                continue
            for there in self.vertical_connectors:
                if (there["floor_id"] == target_floor and there["kind"] == kind
                        and self._usable(there, accessible)
                        and self._connector_group[there["id"]] == self._connector_group[here["id"]]
                        and there["id"] != here["id"]):
                    pairs.append((here["landing_node_id"], there["landing_node_id"]))
        return pairs


class PathFinder:
    UNVERIFIED_PENALTY = 3.0

    def __init__(self, graph: Graph, allow_unverified: bool = True):
        self.graph = graph
        self.allow_unverified = allow_unverified

    def shortest(self, starts: dict[str, float], goals: set[str], accessible: bool = False) -> Path | None:
        """Cheapest path from any start node (with its initial cost) to any goal node.

        accessible=True skips edges that are explicitly not wheelchair accessible."""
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
                return self._build(node_id, previous, starts, accessible)
            for neighbor, edge in self.graph.neighbors(node_id, self.allow_unverified):
                if accessible and edge.get("wheelchair_accessible") is False:
                    continue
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
    def _build(goal: str, previous: dict, starts: dict[str, float], accessible: bool = False) -> Path:
        nodes, warnings, cost = [goal], [], 0.0
        length: float | None = 0.0
        current = goal
        while previous.get(current) is not None:
            parent, edge = previous[current]
            cost += float(edge.get("cost", 1.0))
            edge_length = edge.get("length_m")
            length = None if (length is None or edge_length is None) else length + float(edge_length)
            if not edge.get("enabled", True) and edge.get("review_reason"):
                warnings.append(edge["review_reason"])
            if accessible and edge.get("wheelchair_accessible") is None:
                warnings.append(ACCESS_UNKNOWN_WARNING)
            nodes.append(parent)
            current = parent
        offset = starts.get(current, 0.0)
        if offset > 0:  # start was snapped from a map point: that stretch has no metric length
            length = None
        cost += offset
        nodes.reverse()
        warnings.reverse()
        return Path(node_ids=nodes, cost=cost, warnings=list(dict.fromkeys(warnings)), length_m=length)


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
        floor_id, starts, origin = self._resolve_start(request)
        legs: list[RouteLeg] = []
        visited: list[Place] = []
        warnings: list[str] = []
        if origin is not None:
            warnings.append(SNAPPED_START_WARNING)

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
            if request.accessible and destination.category in UNSUITABLE_FOR_WHEELCHAIR:
                raise RouteNotFound(f"'{destination.name}' is not suitable for a wheelchair; use a lift.")
            if self._access(destination) is None:
                raise RouteNotFound(INVALID_POSITION.format(radius=MAX_SNAP_PX, what=f"'{destination.name}'")
                                    + " No route is drawn to it (it would cross walls).")
            targets = [destination]
        elif request.to_category:
            targets = [p for p in self.places.search(category=request.to_category)
                       if self._access(p) is not None]
            if request.accessible:  # a wheelchair is never sent to stairs or an escalator
                targets = [p for p in targets if p.category not in UNSUITABLE_FOR_WHEELCHAIR]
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
        if origin is not None and legs:
            legs[0].points.insert(0, origin)        # draw the stretch from the start point to its node (<= 100 px)
            legs[0].length_m = None                 # that stretch has no metric length
        return Route(destination=destination, legs=legs, visited_places=visited,
                     warnings=list(dict.fromkeys(warnings)), cost_unit=self.graph.cost_unit,
                     accessible=request.accessible)

    # ----------------------------------------------------------------- helpers
    def _access(self, place: Place) -> tuple[str, float, bool] | None:
        """(graph node, 0.0, False) where a route to the place ends: its mapped entrance, if that node
        has an enabled corridor. Never a guessed "nearest corridor" - that line would cut through walls."""
        if place.routable and self.graph.is_connected(place.entrance_node_id):
            if self.graph.floor_of(place.entrance_node_id) == place.floor_id and self._near(place):
                return place.entrance_node_id, 0.0, False
        return None

    def _near(self, place: Place) -> bool:
        """True if the entrance node lies within MAX_SNAP_PX of the place position on the plan."""
        nx, ny = self.graph.point(place.entrance_node_id)
        return math.hypot(nx - place.x, ny - place.y) <= MAX_SNAP_PX

    def _resolve_start(self, request: RouteRequest):
        """-> (floor, {start node: initial cost}, origin point if the start was snapped to the graph)."""
        if request.from_place_id:
            place = self.places.get(request.from_place_id)
            if place is None:
                raise KeyError(f"Unknown start place '{request.from_place_id}'")
            if self._access(place) is not None:
                return place.floor_id, {place.entrance_node_id: 0.0}, None
            raise RouteNotFound(INVALID_POSITION.format(radius=MAX_SNAP_PX, what=f"'{place.name}'")
                                + " A route cannot start from it (it would cross walls).")
        elif request.floor_id is not None and request.x is not None and request.y is not None:
            floor_id, x, y = request.floor_id, request.x, request.y
        else:
            raise ValueError("A start place or a start point (floor, x, y) is required")
        nearest = self.graph.nearest_nodes(floor_id, x, y, limit=1)   # one node: never pick another across a wall
        if not nearest:
            raise RouteNotFound(INVALID_POSITION.format(radius=MAX_SNAP_PX, what=f"the start point on floor {floor_id}"))
        return floor_id, dict(nearest), (x, y)

    def _best_segment(self, floor_id: str, starts: dict[str, float], targets: list[Place],
                      accessible: bool) -> tuple[Place, list[RouteLeg], list[str]] | None:
        best: tuple[float, Place, list[RouteLeg], list[str]] | None = None
        by_floor: dict[str, list[Place]] = defaultdict(list)
        for place in targets:
            by_floor[place.floor_id].append(place)
        for target_floor, places in by_floor.items():
            goals: dict[str, Place] = {}
            for p in sorted(places, key=lambda q: self._access(q)[2]):   # real entrances win a shared node
                goals.setdefault(self._access(p)[0], p)
            if target_floor == floor_id:
                path = self.finder.shortest(starts, set(goals), accessible)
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
        for kind in (ACCESSIBLE_CONNECTOR_KINDS if accessible else CONNECTOR_KINDS):
            pairs = self.graph.connector_pairs(floor_id, target_floor, kind, accessible)
            verified = bool(pairs)
            if not verified:  # pairing not in the data yet: any connector of this kind, with a warning
                up = self.graph.connector_landings(floor_id, kind, accessible)
                down = self.graph.connector_landings(target_floor, kind, accessible)
                pairs = [(u, d) for u in up for d in down]
            for first, second in self._best_pairs(starts, goals, pairs, accessible):
                cost = first.cost + second.cost
                if best is None or cost + FLOOR_CHANGE_COST < best[0]:
                    place = goals[second.node_ids[-1]]
                    legs = [
                        self._leg(first, {"action": "walk_to",
                                          "target": self._connector_names.get(first.node_ids[-1], kind),
                                          "connector": kind, "then_floor": target_floor}),
                        self._leg(second, {"action": "walk_to", "target": place.name, "then_floor": None,
                                           "arrive_by": kind,
                                           "from_connector": self._connector_names.get(second.node_ids[0], kind)}),
                    ]
                    best = (cost + FLOOR_CHANGE_COST, place, legs,
                            first.warnings + second.warnings + ([] if verified else [CROSS_FLOOR_WARNING]))
        return best

    def _best_pairs(self, starts, goals, pairs, accessible):
        """For each (landing here, landing there) pair, yield the two paths of the cheapest combination."""
        reach_up: dict[str, Path | None] = {}
        for up, down in pairs:
            if up not in reach_up:
                reach_up[up] = self.finder.shortest(starts, {up}, accessible)
            first = reach_up[up]
            if first is None:
                continue
            second = self.finder.shortest({down: 0.0}, set(goals), accessible)
            if second is not None:
                yield first, second

    def _leg(self, path: Path, instruction: dict[str, Any]) -> RouteLeg:
        return RouteLeg(floor_id=self.graph.floor_of(path.node_ids[0]), node_ids=path.node_ids,
                        points=[self.graph.point(n) for n in path.node_ids], cost=path.cost,
                        instruction=instruction, length_m=path.length_m)

