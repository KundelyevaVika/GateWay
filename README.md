<p align="center">
  <img src="docs/logo.png" alt="Gateway" width="420">
</p>

<h3 align="center">Ask the airport. Get help in one tap.</h3>

<p align="center">
  A mobile web assistant for passengers at Bratislava Airport (BTS) — built by <b>PrompTeam</b> at Hackathon 2026.
</p>

<p align="center">
  <img src="docs/ai.gif" alt="AI assistant" width="260">
  &nbsp;&nbsp;
  <img src="docs/help.gif" alt="Emergency help button" width="260">
</p>

---

## Features

| | |
|---|---|
| 🤖 **AI assistant** | Ask in plain English or Slovak: *"Where is my gate?"*, *"Can I take liquids?"*. Short answers built from checked facts, with sources and a one-tap route. |
| 🆘 **Emergency help button** | One tap calls a real staff member. The passenger picks a reason (wheelchair, unwell, lost, child…); location and flight are attached automatically. Staff see requests on `/staff`, urgent first, and the passenger sees *"Anna is coming to you"* live. |
| 🗺️ **Terminal navigation** | Step-by-step route to the gate across 3 floors, step-free (lifts only) on request, pinch-to-zoom on phones. |
| ✈️ **Flight status & board** | Live departures/arrivals, gate, delay, boarding time, flight card with a map. Flights that have not landed yet survive a restart. |
| ⏱️ **Airline deadlines** | Check-in, bag-drop and gate cut-offs from the airlines' published rules (Ryanair, Wizz Air and more). |
| 🛡️ **Security rules** | Official airport rules (liquids, security, transport, passenger rights) with links to the source. |

The app works in **English and Slovak**, in any phone browser — nothing to install.

> ⚠️ AI can make mistakes. Gates, delays and boarding times in this demo are **simulated** (see [Honest data](#honest-data)).

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python run.py                     # → http://localhost:8000
```

| URL | What |
|---|---|
| `http://localhost:8000` | the app (open on a phone via a VS Code tunnel: Ports → 8000 → Public) |
| `http://localhost:8000/staff` | staff screen with help requests |
| `http://localhost:8000/docs` | all API endpoints (Swagger) |
| `http://localhost:8000/api/health` | is everything ready? (`llm_ready`, `flights`, `airport`) |

On Windows you can also double-click `start_demo.bat`.
Without an AI model everything except the chat still works.

Tests: `pytest` — 176 tests, no internet or AI needed.

## Configuration

Create `.env` in the project root (it is git-ignored — never commit keys):

```env
# AI: hackathon PERUN API (OpenAI-compatible)
PERUN_BASE_URL=https://api.telit-hackathon2026.com/v1
PERUN_API_KEY=your-key-here
LLM_MODEL=deepseek-v4.1-flash      # or gpt-oss-120b, glm-5.3-flash
LLM_REASONING_EFFORT=low

# Airport: LZIB (Bratislava, default) or EKCH (Copenhagen)
GATEWAY_AIRPORT=LZIB

# Optional: live departures from the official bts.aero board (demo only)
# GATEWAY_BTS_BOARD=1
```

* **No `.env`?** The server falls back to a local [Ollama](https://ollama.com) model (`ollama pull llama3.2`).
* **Flights** come from [OpenSky Network](https://opensky-network.org). Put an OpenSky `credentials.json`
  (`clientId`, `clientSecret`) in the root for live data. Without it — or if OpenSky rejects the key —
  the recorded day in `data/opensky_sample.json` is used, so the demo always has flights.
  Flights are refreshed on every server start; by hand: `python -m gateway.ingest.updater --source opensky`.

## How the AI stays honest

```
Question ──▶ Grounder fetches facts ──▶ LLM writes a short answer ──▶ Answer + sources + route
             (flight, map, rules,        (PERUN / Ollama, JSON          (UI data comes from the
              airline deadlines)          protocol, tools if needed)      tools, never from the text)
```

Before the model sees the question, the server collects what it needs (`gateway/agent/grounding.py`).
The model only words those facts and may call tools for what is missing:
`get_flight`, `search_flights`, `find_places`, `get_route`, `get_info`, `get_flight_rules`, `call_help`.
It is told never to invent gates, times or places.

## Architecture

```
 Phone (gateway/web) ──HTTP /api──▶ FastAPI (gateway/api, Container = DI)
                                      ├─ agent/     ChatAgent → LLM client + ToolRegistry + Grounder
                                      ├─ api/help   HelpDesk: passenger requests → /staff
                                      ├─ services/  FlightService · PlaceService · RoutePlanner (Dijkstra) · InfoService
                                      └─ ingest/    FlightUpdater: OpenSky / BTS board → FlightConverter
 services ──▶ repositories.py ──▶ data/*.json (map, places, graph, info, airline rules, flights)
```

Only repositories read files, business logic lives in services, and the API and the AI only call
services — so the chat and the screens always show the same data.

| Path | What | Owner |
|---|---|---|
| `data/` | terminal plan, places, walking graph, official info, airline rules | Data & map |
| `gateway/services/routing.py` | graph, Dijkstra, multi-floor routes | Routing |
| `gateway/api/`, `gateway/ingest/`, `run.py` | server, flights, help desk | Server |
| `gateway/agent/` | AI assistant, grounding, tools, prompts | AI |
| `gateway/web/` | mobile web app, staff page | Design & UI |

## API

| Request | Returns |
|---|---|
| `GET /api/flights?type=&status=&city=&airline=&gate=&q=` | flight board with filters |
| `GET /api/flights/{id}` | flight card + time until boarding |
| `POST /api/flights/refresh?source=auto\|opensky\|sample\|bts` | refresh flights |
| `GET /api/places?category=&floor=&q=` | terminal places |
| `GET /api/route?to=&from_place=&via=cafe,toilet&accessible=` | route across floors |
| `GET /api/info/{topic}` | official rules with sources |
| `POST /api/chat` `{message, context}` | AI answer: `reply_text`, `sources`, `flight`, `routes`, `actions` |
| `GET /api/help/reasons` · `POST /api/help` · `GET /api/help/{id}` | passenger: call staff, follow the request |
| `GET /api/help` · `POST /api/help/{id}/status` | staff: list and handle requests |

## Honest data

* Flights are **real** movements from OpenSky (yesterday, shifted to today).
* **Gates, belts, delays, cancellations and boarding times are simulated** — every flight lists them
  in `simulated_fields`, and the UI marks them as demo data.
* The terminal map is the airport's 2018 plan without a scale, so most routes have no walking time.
* The official airport FAQ wins over the old map (e.g. it says there is no pharmacy in the terminal).
* Help requests from the chat are opened by the AI module; sending them to the `/staff` screen is the next step.

## Roadmap

* 🚌 Getting to the airport — and home after landing (bus, train, taxi)
* 🔔 Push alerts for gate changes, boarding and delays
* 📍 Indoor positioning with QR codes or beacons
* 📡 Live gates and statuses from the airport's API
* 🧑‍✈️ Staff app that sends the nearest person to the passenger
* 🌍 More airports (Copenhagen profile is ready)
* 🎙️ Voice and accessibility

## Tech

Python · FastAPI · pydantic · httpx · pytest · PERUN LLM (OpenAI-compatible) / Ollama ·
OpenSky Network · plain HTML/CSS/JS

## Team

**PrompTeam** — data & map · routing · server & help desk · AI assistant · design & UI.
