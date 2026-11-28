from fastapi.testclient import TestClient

from gateway.agent.llm import AgentError, LLMClient
from gateway.api.app import create_app


class OfflineLLM(LLMClient):
    """Behaves like a model server that is not running. A real closed port is not used:
    on Windows connecting to one takes ~2 s and ends as a timeout (504), not "unavailable"."""
    name = "offline"

    async def complete(self, system, messages):
        raise AgentError("llm_unavailable", "Cannot reach Ollama: is it running?")


def client_for(settings, llm=None):
    app = create_app(settings, llm=llm or OfflineLLM())
    app.state.container.flight_updater.update("sample")
    return TestClient(app)


def test_web_app_and_docs_are_served(settings):
    with client_for(settings) as c:
        assert c.get("/").status_code == 200
        assert c.get("/static/app.js").status_code == 200
        assert c.get("/docs").status_code == 200
        assert c.get("/api/floors/f1/image").headers["content-type"] == "image/png"


def test_flight_endpoints(settings):
    with client_for(settings) as c:
        board = c.get("/api/flights", params={"type": "departure"}).json()
        assert board and all(f["type"] == "departure" for f in board)
        card = c.get(f"/api/flights/{board[0]['flight_id'].lower()}").json()
        assert "timing" in card and card["sources"][0]["id"] == "opensky"
        assert c.get("/api/flights/stats").json()["total"] == 96
        assert c.get("/api/flights/XX0000").status_code == 404
        assert c.post("/api/flights/refresh", params={"source": "sample"}).json()["source"] == "sample"
        assert c.post("/api/flights/refresh", params={"source": "opensky"}).status_code == 502


def test_places_route_and_info(settings):
    with client_for(settings) as c:
        gates = c.get("/api/places", params={"category": "gate", "routable": True}).json()
        assert len(gates) == 10
        route = c.get("/api/route", params={"to": "f3:11_gate_5", "from_place": "f1:33_counter_e"}).json()
        assert route["floors"] == ["f1", "f3"]
        assert c.get("/api/route", params={"to": "f3:21_pharmacy", "from_place": "f1:33_counter_e"}).status_code == 409
        assert c.get("/api/route", params={"to": "f3:11_gate_5"}).status_code == 422
        assert c.get("/api/info/left_luggage").json()["sources"][0]["url"].startswith("https://www.bts.aero")


def test_chat_without_ollama_returns_503(settings):
    with client_for(settings) as c:
        r = c.post("/api/chat", json={"message": "hello", "context": {}})
        assert r.status_code == 503 and r.json()["detail"]["code"] == "llm_unavailable"
        assert c.post("/api/chat", json={"message": ""}).status_code == 422
