"""Find an optimal route that must visit a set of place categories.

The airport graph already has a ``find_route`` implementation (in
``find_route.py``) that returns the cheapest path between two node IDs.
This module builds on that to solve a simple *ordered‑visit* problem:

* ``start_id`` – node ID where the journey begins.
* ``end_id``   – node ID where the journey ends.
* ``category_codes`` – a list of numeric category codes (as strings, e.g.
  ``"03"`` for "cafe").  For each code we must visit **one** place of that
  category.  The order of visitation follows the order supplied in the
  list.

The algorithm is greedy but practical for the dataset size:

1. Load ``places_updated.json`` and build a mapping ``code → list of places``.
2. Starting from ``start_id``, for the next required category select the
   place whose *entrance node* yields the smallest travel cost from the
   current node (using ``find_route``).
3. Append the segment route to the overall path, update the current node
   to the chosen place’s ``entrance_node_id`` and continue.
4. After all required categories are visited, append the final segment to
   ``end_id``.

The result mirrors the structure of ``find_route`` – it contains the full
list of node IDs, edge IDs, coordinates, total cost and the IDs of the
places that were visited.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import heapq
import math

def find_route(graph: Dict[str, Any], start_id: str, end_id: str) -> Dict[str, Any]:
    """Compute a shortest path between two node IDs using Dijkstra.
    Returns a dict compatible with the original ``find_route`` output used
    by this module.
    """
    # Build adjacency list (consider bidirectional edges)
    adj: Dict[str, List[Tuple[str, float, str]]] = {}
    edge_lookup: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for e in graph.get("edges", []):
        if not e.get("enabled", True):
            continue
        frm, to = e["from"], e["to"]
        cost = float(e.get("cost", 1))
        adj.setdefault(frm, []).append((to, cost, e["id"]))
        edge_lookup[(frm, to)] = e
        if e.get("bidirectional"):
            adj.setdefault(to, []).append((frm, cost, e["id"]))
            edge_lookup[(to, frm)] = e
    # Dijkstra
    heap = [(0.0, start_id, [])]  # (cost, node, path_edges)
    visited: Dict[str, float] = {start_id: 0.0}
    prev_node: Dict[str, Tuple[str, str]] = {}
    while heap:
        cur_cost, node, _ = heapq.heappop(heap)
        if node == end_id:
            break
        for nbr, w, edge_id in adj.get(node, []):
            new_cost = cur_cost + w
            if nbr not in visited or new_cost < visited[nbr]:
                visited[nbr] = new_cost
                prev_node[nbr] = (node, edge_id)
                heapq.heappush(heap, (new_cost, nbr, []))
    if end_id not in prev_node and start_id != end_id:
        return {"status": "error", "message": f"No path from {start_id} to {end_id}"}
    # Reconstruct path
    node_path: List[str] = []
    edge_path: List[str] = []
    cur = end_id
    while cur != start_id:
        node_path.append(cur)
        prev, e_id = prev_node.get(cur, (None, None))
        if prev is None:
            break
        edge_path.append(e_id)
        cur = prev
    node_path.append(start_id)
    node_path.reverse()
    edge_path.reverse()
    # Build coordinates and node details
    node_dict = {n["id"]: n for n in graph.get("nodes", [])}
    coordinates = []
    nodes_detail = []
    for nid in node_path:
        n = node_dict.get(nid, {})
        nodes_detail.append(n)
        coordinates.append([n.get("x"), n.get("y")])
    return {
        "status": "ok",
        "profile": "verified",
        "node_ids": node_path,
        "edge_ids": edge_path,
        "nodes": nodes_detail,
        "coordinates": coordinates,
        "cost": round(sum(e.get("cost", 0) for e in [edge_lookup.get((node_path[i], node_path[i+1]), {}) for i in range(len(node_path)-1)]), 3),
        "cost_unit": graph.get("cost_unit"),
    }


# ---------------------------------------------------------------------------
# Resolve the places and graph data files relative to the project structure
DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "maps" / "places.json"
GRAPH_FILE = Path(__file__).resolve().parents[1] / "data" / "maps" / "graph.json"
# Load graph once at import time
with GRAPH_FILE.open("r", encoding="utf-8") as _gf:
    GRAPH_DATA = json.load(_gf)


def load_places() -> List[Dict[str, Any]]:
    """Load the list of places from ``places_updated.json``."""
    with DATA_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("places", [])

def _find_nearest_junction(graph: Dict[str, Any], floor_id: str, x: float, y: float) -> str:
    """Return the ID of the junction node on ``floor_id`` whose (x, y) coordinates
    are closest to the supplied point. Uses Euclidean distance. Raises
    ``RuntimeError`` if no matching junction nodes are present on that floor.
    """
    nearest_id: str | None = None
    nearest_dist = math.inf
    for node in graph.get("nodes", []):
        if node.get("kind") != "junction":
            continue
        if node.get("floor_id") != floor_id:
            continue
        nx = node.get("x")
        ny = node.get("y")
        if nx is None or ny is None:
            continue
        dist = math.hypot(nx - x, ny - y)
        if dist < nearest_dist:
            nearest_dist = dist
            nearest_id = node.get("id")
    if nearest_id is None:
        raise RuntimeError(f"No junction nodes found on floor {floor_id!r} in graph data")
    return nearest_id


def build_category_index(places: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Return ``category_code → list of place records``.

    Only places that have a non‑null ``entrance_node_id`` are useful for
    routing because they provide a concrete node in the graph.
    """
    index: Dict[str, List[Dict[str, Any]]] = {}
    for p in places:
        code = p.get("category_code")
        if not code or not p.get("entrance_node_id"):
            continue
        index.setdefault(code, []).append(p)
    return index


def choose_best_place(
    graph: Dict[str, Any],
    current_node: str,
    candidates: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Select the candidate place with the cheapest route from ``current_node``.

    Returns a tuple ``(place, route_segment)`` where ``route_segment`` is the
    result of ``find_route`` from ``current_node`` to the place's
    ``entrance_node_id``.
    """
    best_cost = float("inf")
    best_place = None
    best_route = None
    for place in candidates:
        entrance = place["entrance_node_id"]
        route = find_route(graph, current_node, entrance)
        if route.get("status") != "ok":
            continue
        if route["cost"] < best_cost:
            best_cost = route["cost"]
            best_place = place
            best_route = route
    if best_place is None:
        raise RuntimeError(f"No reachable place for category code {candidates[0].get('category_code')}")
    return best_place, best_route


def concatenate_routes(base: Dict[str, Any], segment: Dict[str, Any]) -> Dict[str, Any]:
    """Merge two ``find_route`` result dictionaries.

    The ``base`` dictionary is modified in‑place and also returned for
    convenience.
    """
    # The first node of the segment is the last node of the base – skip it
    if base["node_ids"]:
        segment_node_ids = segment["node_ids"][1:]
        segment_edge_ids = segment["edge_ids"]
        segment_coords   = segment["coordinates"][1:]
        segment_nodes    = segment["nodes"][1:]
    else:
        segment_node_ids = segment["node_ids"]
        segment_edge_ids = segment["edge_ids"]
        segment_coords   = segment["coordinates"]
        segment_nodes    = segment["nodes"]

    base["node_ids"].extend(segment_node_ids)
    base["edge_ids"].extend(segment_edge_ids)
    base["coordinates"].extend(segment_coords)
    base["nodes"].extend(segment_nodes)
    base["cost"] = round((base.get("cost", 0) + segment["cost"]) * 1000) / 1000
    return base


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def find_path(
    start_x: float,
    start_y: float,
    start_floor_id: str,
    destination_place_id: str,
    category_codes: List[str],
) -> List[Dict[str, Any]]:
    """Find a path starting from a pixel coordinate (`start_x`, `start_y`) on a
    known floor (`start_floor_id`), optionally visiting places of the requested
    ``category_codes`` (in the given order), and ending at the entrance node of
    ``destination_place_id``.

    The ``start_x`` and ``start_y`` values are pixel coordinates in the same
    coordinate system as the nodes defined in ``graph.json``. The function first
    finds the nearest junction node **on the specified floor** to these pixel
    coordinates and uses it as the start of the routing algorithm.

    Returns a list of simplified junction dictionaries containing only the
    ``floor_id``, ``x`` and ``y`` pixel coordinates for each junction traversed.
    """
    """Find a path that starts at a junction, optionally visits places of the
    requested ``category_codes`` (in the given order), and ends at the entrance
    node of ``destination_place_id``.

    Returns a list of *junction* node dictionaries (as they appear in
    ``graph.json``) in the order they are traversed.
    If ``category_codes`` is empty the function simply returns the shortest
    path between ``start_junction_id`` and the destination entrance.
    """
    # Load static data once per module import
    graph = GRAPH_DATA
    # Find the nearest junction on the specified floor to the supplied (x, y) start coordinates
    start_junction_id = _find_nearest_junction(graph, start_floor_id, start_x, start_y)
    places = load_places()
    place_by_id = {p["id"]: p for p in places}
    dest_place = place_by_id.get(destination_place_id)
    if not dest_place:
        raise ValueError(f"Destination place ID {destination_place_id!r} not found")
    dest_entrance = dest_place.get("entrance_node_id")
    if not dest_entrance:
        raise RuntimeError(f"Destination place {destination_place_id} has no entrance node")

    # Build a quick index of category_code → places
    cat_index = build_category_index(places)

    # Helper to accumulate the overall route (same structure used internally)
    overall: Dict[str, Any] = {
        "status": "ok",
        "profile": "verified",
        "node_ids": [start_junction_id],
        "edge_ids": [],
        "nodes": [],
        "coordinates": [],
        "cost": 0.0,
        "cost_unit": graph.get("cost_unit"),
        "visited_places": [],
    }

    current_node = start_junction_id
    # Visit categories in order, if any
    for code in category_codes:
        candidates = cat_index.get(code)
        if not candidates:
            raise ValueError(f"No places found for category code {code}")
        place, segment = choose_best_place(graph, current_node, candidates)
        overall = concatenate_routes(overall, segment)
        overall["visited_places"].append(place["id"])
        current_node = place["entrance_node_id"]

    # Final leg to the destination entrance
    final_segment = find_route(graph, current_node, dest_entrance)
    if final_segment.get("status") != "ok":
        raise RuntimeError("Cannot reach the destination place from the last visited node")
    overall = concatenate_routes(overall, final_segment)

    # Convert node IDs to simplified junction info (floor_id, x, y)
    node_lookup = {n["id"]: n for n in graph.get("nodes", [])}
    junction_path = []
    for nid in overall["node_ids"]:
        node = node_lookup.get(nid)
        if node and node.get("kind") == "junction":
            # Extract only the required fields
            junction_path.append({
                "floor_id": node.get("floor_id"),
                "x": node.get("x"),
                "y": node.get("y"),
            })
    return junction_path


# ---------------------------------------------------------------------------
# Example usage (run as a script)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    # Expected usage: python find_path_with_visits.py <start_x> <start_y> <destination_place_id> [<cat_code1> <cat_code2> ...]
    if len(sys.argv) < 4:
        print(
            "Usage: python find_path_with_visits.py <start_x> <start_y> <destination_place_id> [<cat_code1> <cat_code2> ...]"
        )
        sys.exit(1)

    try:
        start_x = float(sys.argv[1])
        start_y = float(sys.argv[2])
    except ValueError:
        print("Error: start_x and start_y must be numeric coordinates.")
        sys.exit(1)
    destination_place_id = sys.argv[3]
    cat_codes = sys.argv[4:]

    try:
        path_junctions = find_path(start_x, start_y, destination_place_id, cat_codes)
        # Output the list of junction nodes as JSON for easy consumption
        print(json.dumps(path_junctions, indent=2, ensure_ascii=False))
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
