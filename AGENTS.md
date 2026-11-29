# Project context: Gateway — "Ask the Airport"

Answer the user in Russian, short and to the point (all code, comments and docs stay in English).
The user is a hackathon participant who owns the **server (zone 3)**.
Explain in simple words and give ready-to-run commands for Windows (PowerShell / cmd, venv in `.venv`).

## What it is
A hackathon project: a mobile web assistant for passengers at **Bratislava Airport (LZIB / BTS)**.
The passenger asks in the chat ("where is my gate?", "a café on the way?", "is my flight delayed?"),
the AI answers from the server's real data and shows its sources.
A Copenhagen profile (EKCH / CPH) also exists: `GATEWAY_AIRPORT=EKCH`.

## Stack
Python 3.14, FastAPI + uvicorn, pydantic v2, httpx, pytest. Front end: plain HTML/JS/CSS (`gateway/web`).
Run: `.venv\Scripts\activate` → `python run.py` (port 8000). Tests: `pytest` (77 tests, all must pass).

## Architecture (layers, OOP)
```
web (phone) ──HTTP /api──▶ api (FastAPI, Container = DI)
                             ├─ agent/    ChatAgent → LLMClient (PERUN API or Ollama) + ToolRegistry
                             ├─ services/ FlightService, PlaceService, RoutePlanner (Dijkstra), InfoService
                             ├─ api/help  HelpDesk: passengers call staff, /staff page
                             └─ ingest/   FlightUpdater: OpenSky → FlightConverter → data/flights.json
services ──▶ repositories.py ──▶ data/*.json
```
Rule: only repositories read files, logic lives only in services, the API and the AI only call services.

## Team zones (do NOT suggest changes in other people's zones unless asked)
| Zone | Who | Files |
|---|---|---|
| 1. Data | person 1 | `data/` (places.json, graph.json, info.json, floors/) |
| 2. Routing | person 2 | `gateway/services/routing.py` |
| **3. Server** | **me** | `gateway/api/`, `gateway/ingest/`, `gateway/config.py`, `run.py`, `start_demo.bat`, `.gitlab-ci.yml` |
| 4. AI | person 4 | `gateway/agent/` (chat, grounding, tools, prompts, llm, openai_client) |
| 5. UI | person 5 | `gateway/web/` |
| Tests | everyone | `tests/` — everyone edits their own tests |

Git: I work on the `flights` branch; changes reach `main` through Merge Requests (GitLab `git.kpi.fei.tuke.sk/av655gv/gateway`).
Teammates' branches: `agent`, `map`, `routing`.

## Key files of my zone
- `gateway/config.py` — `Settings.from_env()`, reads `.env` (own `load_dotenv`).
- `gateway/ingest/airports.py` — `AirportProfile`: BRATISLAVA (default) and COPENHAGEN.
  CPH gates: piers A, B, D are Schengen; C, E are non-Schengen.
- `gateway/ingest/converter.py` — `FlightConverter`: turns raw OpenSky data into flights and
  **simulates** gates, delays and boarding times (field `simulated_fields`).
- `gateway/ingest/updater.py` — `FlightUpdater`; CLI: `python -m gateway.ingest.updater --source opensky --save-sample`.
  Runs on every server start; keeps earlier-day flights that have not landed yet (`carry_over`, field `arrives_at`).
- `gateway/api/container.py` — wires everything together (DI), picks the LLM client.
- `gateway/api/routes.py` — endpoints; `gateway/api/llm_health.py` — is the AI alive.
- `gateway/api/help.py` — help requests (passenger → staff), stored in `data/help_requests.json`.

## API
`GET /api/health` · `/api/flights?type=&status=&city=&airline=&gate=&q=` · `/api/flights/{id}` ·
`/api/flights/stats` · `POST /api/flights/refresh?source=auto|opensky|sample|bts` ·
`/api/places` · `/api/route?to=&from_place=` · `/api/info/{topic}` · `/api/airport` ·
`POST /api/chat {message, context:{flight_id, location_place_id, needs}}` → `reply_text, sources, flight, routes, actions` ·
`/api/help/reasons` · `POST /api/help` · `/api/help/{id}` · `POST /api/help/{id}/cancel|status` · page `/staff`.

## Project AI
The hackathon's PERUN API (OpenAI-compatible): `https://api.telit-hackathon2026.com/v1`,
models `deepseek-v4.1-flash`, `gpt-oss-120b`, `glm-5.3-flash`. Configured in `.env`
(`PERUN_BASE_URL`, `PERUN_API_KEY`, `LLM_MODEL`). A sleeping model answers 503 + Retry-After.
The Grounder collects facts in advance (`known_facts`); the model answers in JSON and calls the tools
`get_flight`, `search_flights`, `find_places`, `get_route`, `get_info`.
The app supports English and Slovak only (UI switch, keyword lists, AI replies). Slovak words in the keyword lists are intentional.

## Security — mandatory
- **Never** put the API key into code, browser JS or git. The key lives only in `.env`.
- Do not commit `.env`, `credentials.json` (OpenSky), `.venv/`, `Claude outputs/`, `data/help_requests.json`.

## Known limitations
- The map, places and `info.json` are Bratislava's → for Copenhagen there is a route to the gate only when
  `places.json` gets a place named like "Gate A4" (otherwise `gate_place_id = null`).
- Copenhagen flights need OpenSky `credentials.json`; without them and without a saved sample the board is empty.
- The BTS board (`bts_board.py`) works only for Bratislava.
- The web app still requests `/api/airports`, `/api/llm/providers`, `/api/opensky/state/…` (404 here); it falls back by itself.
