import pytest

from gateway.services import RouteNotFound, RouteRequest


def test_route_from_checkin_to_schengen_gate_changes_floor(container):
    route = container.planner.plan(RouteRequest(to_place_id="f3:11_gate_5", from_place_id="f1:33_counter_e"))
    data = route.to_dict()
    assert data["floors"] == ["f1", "f3"]
    assert data["legs"][0]["instruction"]["then_floor"] == "f3"
    assert data["walk_minutes"] is None and data["verified"] is False
    # The "Floor change ... not verified" warning appears only while graph.json has no lift/escalator
    # pairing (connects_to) between these floors; the current map pairs them.
    paired = any(container.planner.graph.connector_pairs("f1", "f3", kind)
                 for kind in ("elevator", "stairs_or_escalator"))
    assert paired or any("Floor change" in w for w in data["warnings"])


def test_accessible_route_uses_only_lifts(container):
    route = container.planner.plan(RouteRequest(to_place_id="f3:11_gate_5", from_place_id="f1:33_counter_e",
                                                accessible=True))
    assert all(leg.instruction.get("connector", "elevator") == "elevator" for leg in route.legs)


def test_stops_on_the_way_are_visited_in_order(container):
    route = container.planner.plan(RouteRequest(to_place_id="f3:11_gate_5", from_place_id="f1:33_counter_e",
                                                via=["cafe", "toilet"]))
    assert [p.category for p in route.visited_places] == ["cafe", "toilets"]


def test_nearest_category_prefers_same_floor(container):
    route = container.planner.plan(RouteRequest(to_category="cafe", from_place_id="f3:11_gate_5"))
    assert route.destination.floor_id == "f3"
    assert route.floors == ["f3"]


def test_place_without_entrance_is_reported_not_invented(container):
    with pytest.raises(RouteNotFound):
        container.planner.plan(RouteRequest(to_place_id="f3:21_pharmacy", from_place_id="f1:33_counter_e"))


def test_start_from_map_point(container):
    route = container.planner.plan(RouteRequest(to_category="toilet", floor_id="f3", x=700, y=120))
    assert route.destination.category == "toilets"
