from dataclasses import replace
from datetime import timedelta

from gateway.services.flights import StatusPolicy


def test_sample_update_writes_todays_board(container):
    flights = container.flights.all()
    assert len(flights) == 96
    assert all(f.scheduled.date() == container.now().date() or f.scheduled.hour < 3 for f in flights)


def test_gates_are_real_and_match_schengen(container):
    schengen_gates = {g.id for g in container.places.gates(schengen=True)}
    other_gates = {g.id for g in container.places.gates(schengen=False)}
    for f in container.flights.search(type="departure"):
        if f.schengen is True:
            assert f.gate_place_id in schengen_gates
        elif f.schengen is False:
            assert f.gate_place_id in other_gates
    athens = [f for f in container.flights.search(type="departure", city="athens")]
    assert athens and all(f.gate_place_id in schengen_gates for f in athens)


def test_arrivals_get_baggage_belts(container):
    arrivals = container.flights.search(type="arrival")
    assert arrivals and all(f.belt_place_id and f.belt_place_id.startswith("f1:02_belt") for f in arrivals)


def test_status_is_derived_from_the_clock(container, fixed_now):
    flight = container.flights.search(type="departure")[0]
    plan = replace(flight, status="scheduled", delay_minutes=0, scheduled=fixed_now + timedelta(minutes=30))
    assert StatusPolicy.status(plan, fixed_now) == "boarding"
    assert StatusPolicy.status(plan, fixed_now - timedelta(hours=2)) == "on_time"
    assert StatusPolicy.status(plan, fixed_now + timedelta(hours=1)) == "departed"
    assert StatusPolicy.status(replace(plan, status="cancelled"), fixed_now) == "cancelled"


def test_lookup_ignores_case_and_spaces(container):
    flight = container.flights.search(type="departure")[0]
    assert container.flights.get(flight.flight_id.lower()).flight_id == flight.flight_id
    assert container.flights.get("nope123") is None
