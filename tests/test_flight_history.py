"""Flights that have not landed yet survive a refresh; every server start downloads flights again."""
from dataclasses import replace
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from gateway.api.app import create_app
from tests.conftest import TZ, ScriptedLLM

NOW = datetime(2026, 11, 29, 0, 30, tzinfo=TZ)          # just after midnight
YESTERDAY = NOW - timedelta(days=1)


def old_flight(flight_id, kind, hh, mm, arrives=None, **extra):
    when = YESTERDAY.replace(hour=hh, minute=mm)
    flight = {"flight_id": flight_id, "type": kind, "airline": "Test Air", "origin": "Bratislava",
              "destination": "Paris", "country": "France", "schengen": True,
              "scheduled": when.isoformat(), "status": "scheduled", "delay_minutes": 0,
              "simulated_fields": ["gate"], **extra}
    if arrives is not None:
        flight["arrives_at"] = (when + arrives).isoformat()
    return flight


def previous_document(flights, icao="LZIB"):
    return {"airport": {"icao": icao, "iata": "BTS", "city": "Bratislava"},
            "generated_at": YESTERDAY.replace(hour=23, minute=59).isoformat(), "flights": flights}


def test_unlanded_flights_of_yesterday_are_kept(container):
    updater = container.flight_updater
    updater.clock = lambda: NOW
    updater.repo.save_document(previous_document([
        old_flight("LATE1", "departure", 23, 40, arrives=timedelta(hours=2)),     # in the air until 01:40
        old_flight("DONE1", "departure", 21, 0, arrives=timedelta(hours=1)),      # landed at 22:00
        old_flight("LANDING", "arrival", 23, 55, delay_minutes=50),               # delayed to 00:45
        old_flight("GONE", "arrival", 23, 10),                                    # landed 23:10
        old_flight("NOPE", "departure", 23, 50, arrives=timedelta(hours=3), status="cancelled"),
        old_flight("NOTIME", "departure", 22, 0),                                 # no arrives_at: +4 h rule
    ]))
    result = updater.update("sample")
    ids = {f.flight_id for f in container.flights.search()}
    assert {"LATE1", "LANDING", "NOTIME"} <= ids
    assert not {"DONE1", "GONE", "NOPE"} & ids
    assert result["carried_over"] == 3
    kept = updater.repo.load_document()
    assert kept["carried_over"] == 3 and all(f.get("carried_over") for f in kept["flights"] if f["flight_id"] == "LATE1")


def test_same_flight_number_today_keeps_both(container):
    updater = container.flight_updater
    updater.clock = lambda: NOW
    updater.update("sample")
    today = updater.repo.load_document()["flights"][0]
    yesterday = dict(today, scheduled=(datetime.fromisoformat(today["scheduled"]) - timedelta(days=1)).isoformat(),
                     arrives_at=(NOW + timedelta(hours=1)).isoformat())
    updater.repo.save_document(previous_document([yesterday]))
    updater.update("sample")
    same = [f for f in updater.repo.load_document()["flights"] if f["flight_id"].split("@")[0] == today["flight_id"]]
    assert len(same) == 2 and same[0]["flight_id"] == f"{today['flight_id']}@{yesterday['scheduled'][8:10]}11"
    # refreshing again does not pile up copies
    updater.update("sample")
    assert len([f for f in updater.repo.load_document()["flights"]
                if f["flight_id"].split("@")[0] == today["flight_id"]]) == 2


def test_other_airport_file_is_not_carried_over(container):
    updater = container.flight_updater
    updater.clock = lambda: NOW
    updater.repo.save_document(previous_document(
        [old_flight("CPH1", "departure", 23, 40, arrives=timedelta(hours=3))], icao="EKCH"))
    assert updater.update("sample")["carried_over"] == 0


def test_departures_know_when_they_land(container):
    flights = container.flight_updater.repo.load_document()["flights"]
    dep = next(f for f in flights if f["type"] == "departure" and f.get("arrives_at"))
    arr = next(f for f in flights if f["type"] == "arrival")
    assert dep["arrives_at"] > dep["scheduled"]
    assert arr["arrives_at"] == (datetime.fromisoformat(arr["scheduled"])
                                 + timedelta(minutes=arr["delay_minutes"])).isoformat()


def test_every_server_start_downloads_flights_again(settings):
    app = create_app(replace(settings, refresh_flights_on_start=True), llm=ScriptedLLM([]))
    repo = app.state.container.flight_updater.repo
    document = previous_document([])
    document["airport"]["icao"] = "LZIB"
    document["generated_at"] = datetime.now(TZ).isoformat()       # looks fresh, still refreshed
    document["marker"] = "old file"
    repo.save_document(document)
    with TestClient(app) as c:
        assert c.get("/api/health").status_code == 200
    assert "marker" not in repo.load_document() and repo.load_document()["flights"]


def test_rejected_opensky_credentials_fall_back_to_the_sample(container, tmp_path, monkeypatch):
    """A 401 from OpenSky must not leave the server without fresh flights."""
    from gateway.ingest.opensky import OpenSkyClient

    def broken(self, airport, begin, end):
        raise RuntimeError("401 Client Error: Unauthorized for url: https://auth.opensky-network.org/...")

    creds = tmp_path / "credentials.json"
    creds.write_text("{}", encoding="utf-8")
    updater = container.flight_updater
    updater.client = OpenSkyClient(creds)
    monkeypatch.setattr(OpenSkyClient, "_fetch", broken)
    result = updater.update("auto")
    assert result["source"] == "sample" and result["flights"] > 0
    assert any("rejected the credentials" in w for w in result["warnings"])
