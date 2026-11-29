# Gateway — Ask the Airport (Bratislava, BTS)

A mobile assistant for passengers at Bratislava Airport. The passenger asks in plain words; the app
answers with a source, shows the flight card and draws the walking route through the terminal.

## Running

**Windows, one command:** double-click `start_demo.bat` (or `start_demo.bat live` for the official
airport departure board). The script creates `.venv`, installs the packages, downloads the model and starts the server.

**By hand:**

```bash
python -m venv .venv && .venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.2                                    # chat model (once)
python run.py                                           # → http://localhost:8000
```

* `http://localhost:8000` — the app (open it on a phone through the VS Code tunnel → Ports → 8000 → Public).
* `http://localhost:8000/staff` — screen for airport staff: help requests from passengers.
* `http://localhost:8000/docs` — every API endpoint in Swagger.
* Without an AI model everything except the chat works: board, flight card, map and routes.
* Flights are downloaded again on every server start. With an OpenSky `credentials.json`
  in the project root the server asks for yesterday live; without it, the recorded day from
  `data/opensky_sample.json` is used. Flights of earlier days that have not landed yet (late departures
  still in the air, delayed arrivals) are kept in the new file and marked `carried_over: true`. By hand: `python -m gateway.ingest.updater --source opensky` or `POST /api/flights/refresh`.
* Tests: `pytest` (needs neither Ollama nor internet).
* Another model: `ollama pull qwen2.5:7b`, then `set OLLAMA_MODEL=qwen2.5:7b` (macOS/Linux: `export ...`)
  before `python run.py`. Models bigger than llama3.2 follow the protocol better but need more memory.

### AI through the hackathon API (PERUN supercomputer) instead of Ollama

A `.env` file in the project root (it is in `.gitignore`, so it never reaches git):

```
PERUN_BASE_URL=https://api.telit-hackathon2026.com/v1
PERUN_API_KEY=<team app key on the demo server, your personal key for development>
LLM_MODEL=deepseek-v4.1-flash
LLM_REASONING_EFFORT=low
```

* Model — the exact name from the table on the hackathon portal: `deepseek-v4.1-flash` (recommended for agents),
  `gpt-oss-120b` (fastest, good Slovak, uses the budget at 0.5×), `glm-5.3-flash`.
  Current list: `python -m gateway.api.llm_health`.
* `LLM_REASONING_EFFORT=low` — the model "thinks" less and answers faster; if a model does not
  support it, the server drops the parameter by itself.
* If the model is asleep, the API answers 503 with a wait time — the server waits and retries by itself.
* Only the server uses the key; it never reaches the browser. Do not paste it into chats and do not commit it.
* The keys stop working after the hackathon: to go back to Ollama, delete `.env`
  (or set `LLM_PROVIDER=ollama`). Any other OpenAI-compatible provider works too
  (`LLM_BASE_URL` / `LLM_API_KEY` / `OPENAI_*`).

### Airport: Bratislava (default) or Copenhagen

`GATEWAY_AIRPORT=LZIB` (default) or `EKCH` in `.env`. The airport decides where flights are downloaded
from (OpenSky), the time zone and the list of real gates: in Copenhagen, Schengen flights get gates on
piers A/B/D and the rest get C/E (`gateway/ingest/airports.py`).

* Copenhagen flights: put `credentials.json` in the root and run once
  `python -m gateway.ingest.updater --source opensky --save-sample` — it downloads yesterday and saves
  it as an offline copy (`gateway/ingest/samples/EKCH.json`), so the demo works without internet.
* The map, places and info in `data/` are Bratislava's. For Copenhagen there is no route to the gate
  (`gate_place_id: null`) until `places.json` has places named like `Gate A4`; gates are then linked to the map automatically.
* The official departure board (`GATEWAY_BTS_BOARD=1`, `start_demo.bat live`) exists only for Bratislava.

### Is everything ready?

`GET /api/health` → `airport` (which airport), `llm_ready: true` (Ollama is running and the model is downloaded,
or the API key was accepted and the model exists), `flights` > 0 and `flights_source` — where the flights come from.
If `llm_ready: false`, `llm.hint` says what to do.

### Official airport board (live gates and statuses)

`GATEWAY_BTS_BOARD=1` (or `start_demo.bat live`) — departures come from the official bts.aero board
(the vertical boarding display page): real gates, delays and statuses, refreshed every
5 minutes (`BTS_REFRESH_MINUTES`). Arrivals still come from OpenSky. If the page is unavailable or its
layout changed, the server logs a warning and keeps working on recorded data.
We found no terms of use of the site that allow or forbid this use (checked 28.11.2026), so the option is
off by default and meant for the demo only; a real product needs the airport's permission.
By hand: `python -m gateway.ingest.updater --source bts`.

### Help: passengers call a staff member

The orange **Help** button on every screen: the passenger picks a reason (wheelchair, feeling unwell,
lost, missed flight, baggage, child, translator, other), can add a note, and their position and flight
are attached automatically. Staff open `/staff`, see the open requests (urgent first), press
"I'm going" and "Done"; the passenger sees the status live. Requests are kept in `data/help_requests.json`
(not in git).

### Demo stand

1. The strongest laptop of the team (a local model needs ~4 GB of memory, qwen2.5:7b ~8 GB).
2. Start Ollama (or put the PERUN key in `.env`), then `start_demo.bat` (or `start_demo.bat live`).
3. Open `/api/health`: `llm_ready: true`.
4. VS Code → Ports → Forward a Port → 8000 → Port Visibility: Public.
   Link for the jury: `https://<your-tunnel>-8000.euw.devtunnels.ms/` ← fill in before the demo.
5. Walk through the demo scenario on a phone.

### If the internet goes down during the demo

Works offline: server, board (flights from `data/opensky_sample.json`), map, routes, info and the chat
(only with a local model). Not working: the tunnel for other people's phones, the PERUN AI and the live board.
So: present from the same laptop on `http://localhost:8000` (browser in mobile mode, F12 → phone) and
keep a recorded video of the demo.

### Before merging

Run `pytest` locally; GitLab runs the tests by itself from `.gitlab-ci.yml` if the server has a runner.

### How the AI gets its facts

Before the model is asked anything, the server picks the data it needs (`gateway/agent/grounding.py`): the selected
flight, the route to the gate, the info topic by keywords, places by category, flights by country/city.
The model receives them as `known_facts` and calls tools only for what is still missing. This way even
a small llama3.2 does not "forget" the selected flight.

Languages: the app works in **English and Slovak**. The interface has an English / Slovenčina switch,
the keyword lists in `grounding.py` and `data/info.json` contain English and Slovak words, and the AI replies
in Slovak to Slovak questions and in English otherwise.

## Architecture

```
 Phone (gateway/web)  ──HTTP /api/...──▶  FastAPI (gateway/api)
                                                │
                    ┌───────────────────────────┼───────────────────────────┐
                    ▼                           ▼                           ▼
            ChatAgent (agent/)            Services (services/)        FlightUpdater (ingest/)
            LLMClient → PERUN / Ollama    FlightService                OpenSkyClient
            ToolRegistry: 5 tools         PlaceService                 FlightConverter
              └── call the same services  RoutePlanner (Graph, Dijkstra)      │
                                          InfoService, SourceCatalog          │
                                                │                             │
                                                ▼                             ▼
                                   Repositories (repositories.py)  ◀──── writes flights.json
                                                │
                                                ▼
                     data/: airport.json, places.json, graph.json, floors/*.png, info.json, flights.json
```

Rule: only repositories read files, business logic lives only in services, the API and the AI only
call services. That is why the AI and the app screens always show the same data.

| Folder / file | What is inside | Owner |
|---|---|---|
| `data/` | terminal plan, places, walking graph, info with sources, flights | 1. Data |
| `gateway/services/routing.py` | `Graph`, `PathFinder`, `RoutePlanner`: route, stops on the way, floor changes | 2. Routing |
| `gateway/api/`, `gateway/ingest/`, `run.py`, `start_demo.bat` | server, flights from OpenSky and the airport board, help desk, demo start | 3. Server |
| `gateway/agent/` | `ChatAgent`, LLM clients, tools, prompt | 4. AI |
| `gateway/web/` | mobile client: assistant, flight, map, board, help button, staff page | 5. UI |
| `tests/` | 77 tests for everything above | everyone |

## API

| Request | Returns |
|---|---|
| `GET /api/flights?type=&status=&city=&airline=&country=&gate=&q=` | board with filters |
| `GET /api/flights/{id}` | flight card + `timing` (time until boarding) |
| `GET /api/flights/stats`, `POST /api/flights/refresh?source=auto\|opensky\|sample\|bts` | summary, refresh |
| `GET /api/places?category=&q=&floor=&routable=` | terminal places |
| `GET /api/route?to=&to_category=&from_place=\|floor&x&y&via=cafe,toilet&accessible=` | route across floors |
| `GET /api/info`, `GET /api/info/{topic}` | rules, transport, passenger rights — with links |
| `GET /api/airport`, `GET /api/floors/{id}/image` | floors and plan images |
| `GET /api/health` | status of the server, flights and AI (`llm_ready`) |
| `POST /api/chat` `{message, context:{flight_id, location_place_id \| floor_id,x,y, needs:["wheelchair"]}}` | AI answer: `reply_text`, `sources`, `flight`, `routes`, `actions`, `ui_flags` |
| `GET /api/help/reasons`, `POST /api/help`, `GET /api/help/{id}`, `POST /api/help/{id}/cancel` | passenger: call staff and follow the request |
| `GET /api/help?all=`, `POST /api/help/{id}/status` `{status: accepted\|done, staff}` | staff: list and handle requests |

## Honest data (part of the pitch: "Can I trust this information?")

* Every AI answer shows its sources and the date they were checked; sources come from the tool results,
  not from the model's text.
* Flights and times are real movements from OpenSky for yesterday, moved to today. **Gates, belts,
  delays, cancellations and boarding times are demo data** (the `simulated_fields` field of every flight,
  marked in the UI). The gates themselves are real: Schengen flights get gates 1–7 (floor 3),
  the rest get 10–13 (floor 2).
* The map is a 2018 plan without a scale, so most routes have no minutes or metres. Unverified
  passages are used only with a warning.
* The official airport FAQ says there is no pharmacy, exchange office or left luggage — this wins over
  the icons on the old map (`data/info.json`).

## Next steps

1. Data: opening hours of places, missing entrances (pharmacy icon, passport control, exit to the taxis),
   the link between arrivals and the street — today no route to the taxis is built from baggage claim.
2. Routing: lengths in metres for the remaining passages → honest walking time.
3. Flights: the official airport board instead of simulated gates and statuses.
