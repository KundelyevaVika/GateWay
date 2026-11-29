from fastapi.testclient import TestClient

from gateway.api.app import create_app
from tests.conftest import ScriptedLLM


def client(settings):
    return TestClient(create_app(settings, llm=ScriptedLLM([])))


def test_passenger_calls_staff_and_staff_handles_it(settings):
    with client(settings) as c:
        reasons = {r["id"]: r for r in c.get("/api/help/reasons").json()}
        assert reasons["mobility"]["urgent"] and "other" in reasons

        r = c.post("/api/help", json={"reason": "mobility", "note": "  need a wheelchair  ",
                                      "place_id": "f1:33_counter_e", "flight_code": "FR123",
                                      "ai_provider": "ignored"})
        assert r.status_code == 201
        req = r.json()
        assert req["status"] == "new" and req["note"] == "need a wheelchair" and req["urgent"]
        assert req["location_text"] != "Location not given"

        # staff screen sees it, takes it, finishes it
        assert req["id"] in [x["id"] for x in c.get("/api/help").json()]
        r = c.post(f"/api/help/{req['id']}/status", json={"status": "accepted", "staff": "Anna"})
        assert r.json()["status"] == "accepted" and r.json()["staff"] == "Anna"
        assert c.get(f"/api/help/{req['id'].lower()}").json()["status"] == "accepted"
        assert c.post(f"/api/help/{req['id']}/status", json={"status": "done"}).json()["status"] == "done"
        assert req["id"] not in [x["id"] for x in c.get("/api/help").json()]
        assert req["id"] in [x["id"] for x in c.get("/api/help?all=true").json()]
        # a closed request cannot be reopened or cancelled
        assert c.post(f"/api/help/{req['id']}/cancel").status_code == 409


def test_help_errors_and_point_location(settings):
    with client(settings) as c:
        assert c.post("/api/help", json={"reason": "teleport"}).status_code == 422
        assert c.get("/api/help/NOPE00").status_code == 404
        r = c.post("/api/help", json={"reason": "lost", "floor_id": "f2", "x": 100.4, "y": 50})
        assert "x=100" in r.json()["location_text"]
        assert c.post(f"/api/help/{r.json()['id']}/cancel").json()["status"] == "cancelled"


def test_urgent_requests_come_first_and_survive_restart(settings):
    with client(settings) as c:
        first = c.post("/api/help", json={"reason": "baggage"}).json()["id"]
        urgent = c.post("/api/help", json={"reason": "medical"}).json()["id"]
        assert [x["id"] for x in c.get("/api/help").json()][:2] == [urgent, first]
    with client(settings) as c:  # new app, same data folder
        assert {first, urgent} <= {x["id"] for x in c.get("/api/help").json()}
        assert c.get("/staff").status_code == 200
