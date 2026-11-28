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
# Resolve the places data file relative to the project structure
DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "maps" / "places.json"


def load_places() -> List[Dict[str, Any]]:
    """Load the list of places from ``places_updated.json``."""
    with DATA_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("places", [])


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


def find_route_visiting_categories(
    graph: Dict[str, Any],
    start_id: str,
    end_id: str,
    category_codes: List[str],
) -> Dict[str, Any]:
    """Return a route that visits one place of each supplied category code.

    The order of visitation follows the order of ``category_codes``.
    The returned structure mirrors ``find_route`` and includes an extra
    field ``visited_places`` – a list of the place IDs that were selected.
    """
    places = load_places()
    cat_index = build_category_index(places)

    # Initialise the overall route with a trivial start segment (zero cost)
    overall: Dict[str, Any] = {
        "status": "ok",
        "profile": "verified",
        "node_ids": [start_id],
        "edge_ids": [],
        "nodes": [],  # will be filled later
        "coordinates": [],
        "cost": 0.0,
        "cost_unit": graph.get("cost_unit"),
        "distance_m": None,
        "duration_s": None,
        "warning": None,
        "visited_places": [],
    }

    current_node = start_id
    for code in category_codes:
        candidates = cat_index.get(code)
        if not candidates:
            raise ValueError(f"No places found for category code {code}")
        place, segment = choose_best_place(graph, current_node, candidates)
        overall = concatenate_routes(overall, segment)
        overall["visited_places"].append(place["id"])
        current_node = place["entrance_node_id"]

    # Final segment to the destination
    final_segment = find_route(graph, current_node, end_id)
    if final_segment.get("status") != "ok":
        raise RuntimeError("Cannot reach end point from last visited place")
    overall = concatenate_routes(overall, final_segment)
    return overall


# ---------------------------------------------------------------------------
# Example usage (run as a script)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 5:
        print(
            "Usage: python find_route_with_visits.py <graph.json> <start_node> <end_node> <cat_code1> [<cat_code2> ...]"
        )
        sys.exit(1)

    graph_path = sys.argv[1]
    start_node = sys.argv[2]
    end_node = sys.argv[3]
    cat_codes = sys.argv[4:]

    with open(graph_path, "r", encoding="utf-8") as f:
        graph_data = json.load(f)

    result = find_route_visiting_categories(graph_data, start_node, end_node, cat_codes)
    print(json.dumps(result, indent=2, ensure_ascii=False))
