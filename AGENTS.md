# Контекст проекта Gateway — «Ask the Airport»

Отвечай на русском, коротко и по делу. Пользователь — участница хакатона, отвечает за **сервер (зона 3)**.
Объясняй простыми словами, давай готовые команды для Windows (PowerShell / cmd, venv в `.venv`).

## Что это
Хакатон-проект: мобильный веб-помощник для пассажиров аэропорта **Копенгаген (EKCH / CPH)**.
Пассажир спрашивает в чате («где мой гейт?», «где кафе по пути?», «рейс задерживается?»),
ИИ отвечает на основе реальных данных сервера и показывает источники.
Раньше проект делался для Братиславы (LZIB) — этот профиль остался, переключается `GATEWAY_AIRPORT=LZIB`.

## Стек
Python 3.14, FastAPI + uvicorn, pydantic v2, httpx, pytest. Фронтенд — чистые HTML/JS/CSS (`gateway/web`).
Запуск: `.venv\Scripts\activate` → `python run.py` (порт 8000). Тесты: `pytest` (54 теста, все должны проходить).

## Архитектура (слои, ООП)
```
web (телефон) ──HTTP /api──▶ api (FastAPI, Container = DI)
                               ├─ agent/    ChatAgent → LLMClient (PERUN API или Ollama) + ToolRegistry
                               ├─ services/ FlightService, PlaceService, RoutePlanner (Dijkstra), InfoService
                               └─ ingest/   FlightUpdater: OpenSky → FlightConverter → data/flights.json
services ──▶ repositories.py ──▶ data/*.json
```
Правило: файлы читают только репозитории, логика — только в сервисах, API и ИИ лишь вызывают сервисы.

## Зоны команды (НЕ предлагай правки в чужих зонах без явной просьбы)
| Зона | Кто | Файлы |
|---|---|---|
| 1. Данные | человек 1 | `data/` (places.json, graph.json, info.json, floors/) |
| 2. Маршруты | человек 2 | `gateway/services/routing.py` |
| **3. Сервер** | **я** | `gateway/api/`, `gateway/ingest/`, `gateway/config.py`, `run.py`, `start_demo.bat`, `.gitlab-ci.yml` |
| 4. ИИ | человек 4 | `gateway/agent/` (chat, grounding, tools, prompts, llm, openai_client) |
| 5. Интерфейс | человек 5 | `gateway/web/` |
| Тесты | все | `tests/` — каждый правит свои тесты |

Git: работаю в ветке `flights`, в `main` — через Merge Request (GitLab `git.kpi.fei.tuke.sk/av655gv/gateway`).
Ветки коллег: `agent`, `map`, `routing`.

## Ключевые файлы моей зоны
- `gateway/config.py` — `Settings.from_env()`, читает `.env` (свой `load_dotenv`).
- `gateway/ingest/airports.py` — `AirportProfile`: COPENHAGEN (по умолчанию) и BRATISLAVA.
  Гейты CPH: пирсы A, B, D — Шенген; C, E — не Шенген.
- `gateway/ingest/converter.py` — `FlightConverter`: из сырых данных OpenSky делает рейсы,
  **симулирует** гейты, задержки, время посадки (поле `simulated_fields`).
- `gateway/ingest/updater.py` — `FlightUpdater`; CLI: `python -m gateway.ingest.updater --source opensky --save-sample`.
- `gateway/api/container.py` — собирает всё (DI), выбирает LLM-клиент.
- `gateway/api/routes.py` — эндпоинты; `gateway/api/llm_health.py` — проверка, жив ли ИИ.

## API
`GET /api/health` · `/api/flights?type=&status=&city=&airline=&gate=&q=` · `/api/flights/{id}` ·
`/api/flights/stats` · `POST /api/flights/refresh?source=auto|opensky|sample|bts` ·
`/api/places` · `/api/route?to=&from_place=` · `/api/info/{topic}` · `/api/airport` ·
`POST /api/chat {message, context:{flight_id, location_place_id, needs}}` → `reply_text, sources, flight, routes, actions`.

## ИИ проекта
PERUN API хакатона (OpenAI-совместимый): `https://api.telit-hackathon2026.com/v1`,
модели `deepseek-v4.1-flash`, `gpt-oss-120b`, `glm-5.3-flash`. Настраивается в `.env`
(`PERUN_BASE_URL`, `PERUN_API_KEY`, `LLM_MODEL`). Спящая модель отвечает 503 + Retry-After.
Grounder заранее подбирает факты (`known_facts`), модель отвечает JSON-ом и вызывает инструменты
`get_flight`, `search_flights`, `find_places`, `get_route`, `get_info`.

## Безопасность — обязательно
- **Никогда** не вставляй API-ключ в код, в браузерный JS или в git. Ключ только в `.env`.
- `.env`, `credentials.json` (OpenSky), `.venv/`, `Claude outputs/` — не коммитить.

## Известные ограничения
- Карта, места и `info.json` пока братиславские → маршрут до гейта CPH есть, только если в `places.json`
  появится место с названием вроде «Gate A4» (иначе `gate_place_id = null`).
- Рейсы CPH требуют `credentials.json` OpenSky; без них и без сохранённого sample табло пустое.
- Табло BTS (`bts_board.py`) работает только для Братиславы.
