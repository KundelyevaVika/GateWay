"""Switching the flight board between airports (Copenhagen by default, Bratislava for the old map)."""
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from gateway.api.container import Container
from gateway.ingest.airports import COPENHAGEN, get_profile
from gateway.ingest.opensky import OpenSkyError
from tests.conftest import ScriptedLLM, afternoon

DAY = int(datetime(2026, 11, 27, tzinfo=timezone.utc).timestamp())
RAW_CPH = {
    "query": {"begin": DAY, "end": DAY + 86399},
    "departures": [
        {"icao24": "1", "callsign": "SAS1415", "firstSeen": DAY + 50000, "estArrivalAirport": "ESSA"},
        {"icao24": "2", "callsign": "BAW815", "firstSeen": DAY + 52000, "estArrivalAirport": "EGLL"},
        {"icao24": "3", "callsign": "NOZ123", "firstSeen": DAY + 54000, "estArrivalAirport": "EKCH"},
    ],
    "arrivals": [
        {"icao24": "4", "callsign": "DLH2440", "lastSeen": DAY + 51000, "estDepartureAirport": "EDDF"},
    ],
}


class NoOpenSky:
    has_credentials = False


class FakeOpenSky:
    has_credentials = True

    def fetch(self, airport, begin, end):
        assert airport == "EKCH"
        return RAW_CPH


@pytest.fixture()
def cph(settings, tmp_path):
    s = replace(settings, airport="EKCH", use_bts_board=True)
    c = Container(s, llm=ScriptedLLM([]), clock=afternoon)
    c.flight_updater.sample_path = tmp_path / "EKCH.json"
    return c


def test_profile_lookup():
    assert get_profile("cph") is COPENHAGEN and get_profile("EKCH").timezone == "Europe/Copenhagen"
    with pytest.raises(ValueError):
        get_profile("XXXX")


def test_copenhagen_gates_follow_schengen(cph):
    cph.flight_updater.client = FakeOpenSky()
    result = cph.flight_updater.update("auto")
    assert result["source"] == "opensky" and cph.flight_updater.board is None   # no bts board for CPH
    stockholm, london = cph.flights.get("SAS1415"), cph.flights.get("BAW815")
    assert stockholm.origin == "Copenhagen" and stockholm.gate[5] in "ABD"      # Schengen piers
    assert london.gate[5] in "CE"                                               # non-Schengen piers
    assert stockholm.gate_place_id is None                                      # CPH map not loaded yet
    assert cph.flights.get("NOZ123") is None                                    # EKCH->EKCH loop dropped
    arrival = cph.flights.get("DLH2440")
    assert arrival.destination == "Copenhagen" and arrival.belt is None         # no invented belts
    assert cph.flight_repo.load_document()["airport"]["icao"] == "EKCH"


def test_switching_airport_forces_refresh(cph, container):
    # `container` wrote a Bratislava board; a Copenhagen updater must not accept it as fresh
    cph.flight_updater.repo = container.flight_repo
    assert container.flight_updater.is_fresh() and not cph.flight_updater.is_fresh()


def test_no_credentials_and_no_sample_explains_what_to_do(cph):
    cph.flight_updater.client = NoOpenSky()
    with pytest.raises(OpenSkyError) as exc:
        cph.flight_updater.update("auto")
    assert "--save-sample" in str(exc.value)


def test_save_sample_then_offline(cph):
    cph.flight_updater.client = FakeOpenSky()
    cph.flight_updater.update("opensky", save_sample=True)
    assert cph.flight_updater.sample_path.is_file()
    cph.flight_updater.client = NoOpenSky()
    assert cph.flight_updater.update("auto")["source"] == "sample"


def test_multi_airport_api_endpoints(settings):
    from fastapi.testclient import TestClient
    from gateway.api.app import create_app

    app = create_app(settings, llm=ScriptedLLM([]))
    app.state.container.flight_updater.update("sample")
    with TestClient(app) as client:
        airports = client.get("/api/airports").json()
        icaos = {a["icao"] for a in airports}
        assert {"LZIB", "EKCH", "LOWW", "LGAV", "LKPR", "EGSS", "LEBL"}.issubset(icaos)

        for code, city in (("LOWW", "Vienna"), ("LGAV", "Athens"), ("EKCH", "Copenhagen"), ("LEBL", "Barcelona")):
            board = client.get("/api/flights", params={"airport": code}).json()
            assert len(board) > 20
            assert any(f["origin"] == city or f["destination"] == city for f in board)
            assert board[0]["origin_lat"] is not None and board[0]["destination_lat"] is not None
