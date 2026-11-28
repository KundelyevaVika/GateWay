"""Server tasks: AI readiness in /api/health, official board ingestion, offline fallback."""
import asyncio
from dataclasses import replace
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from gateway.agent import OllamaClient
from gateway.api.app import create_app
from gateway.api.llm_health import LLMHealthCheck
from gateway.ingest.bts_board import BoardParser, BtsBoardClient, BtsBoardError, map_status
from gateway.ingest.opensky import OpenSkyError
from tests.conftest import TZ

# Same columns as the airport's vertical boarding display: FLIGHT | TO | SCH | EST
BOARD_HTML = """
<table><thead><tr><th>FLIGHT</th><th>TO</th><th>SCH</th><th>EST</th></tr></thead><tbody>
<tr><td>W67051 Wizz Air Hungary</td><td>NICE <span>GATE 07</span></td><td>19:20 DEP 11.8. 19:20</td><td>19:29</td></tr>
<tr><td>FR7109 Ryanair</td><td>MALTA GATE 07</td><td>20:35 <b>DELAYED</b></td><td>21:25</td></tr>
<tr><td>FR4223 Ryanair</td><td>DUBLIN GATE 10</td><td>21:00 BOARDING</td><td>21:00</td></tr>
<tr><td>FR2315 Ryanair</td><td>LONDON-STANSTED GATE 11</td><td>23:20</td><td>23:20</td></tr>
<tr><td>W67001 Wizz Air Hungary</td><td>KOSICE</td><td>06:00</td><td>06:00</td></tr>
</tbody></table>"""


class FakeBoard:
    def __init__(self, rows=None, error=None):
        self.rows, self.error = rows, error

    def fetch(self):
        if self.error:
            raise BtsBoardError(self.error)
        return self.rows


# ------------------------------------------------------------------ official board
def test_board_parser_reads_rows_gates_and_statuses():
    rows = BoardParser.parse(BOARD_HTML)
    assert [r.flight_id for r in rows] == ["W67051", "FR7109", "FR4223", "FR2315", "W67001"]
    assert rows[1].destination == "MALTA" and rows[1].gate == 7 and rows[1].expected == "21:25"
    assert rows[3].destination == "LONDON-STANSTED" and rows[4].gate is None
    assert [map_status(r.raw_status) for r in rows] == ["departed", "delayed", "boarding", None, None]


def test_board_client_rejects_unrecognised_page():
    http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="<html>new layout</html>")))
    with pytest.raises(BtsBoardError):
        BtsBoardClient(http=http).fetch()


def test_board_flights_use_real_gates_and_keep_live_status(container):
    now = datetime(2026, 11, 28, 20, 0, tzinfo=TZ)
    flights = container.flight_updater.converter.from_board(BoardParser.parse(BOARD_HTML), now)
    malta, dublin, kosice = flights[1], flights[2], flights[4]
    assert malta["gate_place_id"] == "f3:11_gate_7" and malta["delay_minutes"] == 50 and malta["status"] == "delayed"
    assert dublin["gate_place_id"] == "f2:11_gate_10" and dublin["live_status"] is True
    assert kosice["scheduled"].startswith("2026-11-29T06:00")      # board wrapped past midnight
    assert "gate" not in malta["simulated_fields"] and "status" in flights[3]["simulated_fields"]


def test_updater_merges_board_departures_with_sample_arrivals(container):
    updater = container.flight_updater
    updater.board = FakeBoard(rows=BoardParser.parse(BOARD_HTML))
    result = updater.update("auto")
    assert result["source"] == "bts+sample"
    departures = container.flights.search(type="departure")
    assert {f.flight_id for f in departures} == {"W67051", "FR7109", "FR4223", "FR2315", "W67001"}
    assert container.flights.get("FR7109").status == "delayed"          # live status not recomputed
    assert container.flights.search(type="arrival")                     # arrivals still there


# ------------------------------------------------------------------------- offline
def test_offline_everything_falls_back_to_the_sample(container):
    updater = container.flight_updater
    updater.board = FakeBoard(error="no network")

    class Offline:
        has_credentials = True

        def fetch(self, *a):
            raise OpenSkyError("no network")

    updater.client = Offline()
    result = updater.update("auto")
    assert result["source"] == "sample" and len(result["warnings"]) == 2
    assert len(container.flights.all()) == 96


def test_explicit_board_refresh_reports_failure(settings):
    app = create_app(settings, llm=OllamaClient("http://127.0.0.1:9", "llama3.2", timeout_s=1))
    app.state.container.flight_updater.board = FakeBoard(error="down")
    with TestClient(app) as c:
        r = c.post("/api/flights/refresh", params={"source": "bts"})
        assert r.status_code == 502 and r.json()["detail"]["code"] == "bts_board_failed"


# --------------------------------------------------------------------- llm_ready
def health_with(handler) -> LLMHealthCheck:
    return LLMHealthCheck("http://ollama", "llama3.2",
                          http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_llm_health_variants():
    ready = health_with(lambda r: httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}]}))
    missing = health_with(lambda r: httpx.Response(200, json={"models": [{"name": "qwen2.5:7b"}]}))
    assert asyncio.run(ready.check())["ready"] is True
    status = asyncio.run(missing.check())
    assert status["ready"] is False and status["reason"] == "model_not_installed"

    def refuse(request):
        raise httpx.ConnectError("refused")
    assert asyncio.run(health_with(refuse).check())["reason"] == "ollama_not_running"


def test_health_reports_llm_ready(settings):
    settings = replace(settings, ollama_url="http://127.0.0.1:9")
    app = create_app(settings, llm=OllamaClient("http://127.0.0.1:9", "llama3.2", timeout_s=1))
    app.state.container.flight_updater.update("sample")
    with TestClient(app) as c:
        body = c.get("/api/health").json()
        assert body["llm_ready"] is False and body["llm"]["reason"] == "ollama_not_running"
        assert body["flights"] == 96 and "sample" in body["flights_source"]
