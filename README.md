# Gateway — Ask the Airport (Bratislava, BTS)

Мобильный помощник пассажира аэропорта Братиславы. Пассажир спрашивает словами — приложение
отвечает с источником, показывает карточку рейса и рисует маршрут по терминалу.

## Запуск за 4 команды

```bash
python -m venv .venv && .venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.2                                    # модель для чата (один раз)
python run.py                                           # → http://localhost:8000
```

* `http://localhost:8000` — приложение (откройте на телефоне через туннель VS Code → Ports → 8000 → Public).
* `http://localhost:8000/docs` — все API-эндпоинты в Swagger.
* Без Ollama работает всё, кроме чата: табло, карточка рейса, карта и маршруты.
* Рейсы обновляются сами при старте сервера (раз в день). С `credentials.json` от OpenSky в корне
  проекта — живой запрос за вчера; без него — записанный день из `data/opensky_sample.json`.
  Вручную: `python -m gateway.ingest.updater --source opensky` или кнопка `POST /api/flights/refresh`.
* Тесты: `pytest` (не нужны ни Ollama, ни интернет).
* Другая модель: `ollama pull qwen2.5:7b`, затем `set OLLAMA_MODEL=qwen2.5:7b` (macOS/Linux: `export ...`)
  перед `python run.py`. Модели крупнее llama3.2 лучше следуют протоколу, но им нужно больше памяти.

### Как ИИ получает факты
Перед вопросом к модели сервер сам подбирает нужные данные (`gateway/agent/grounding.py`): выбранный
рейс, маршрут до гейта, тему справки по ключевым словам, места по категории, рейсы по стране/городу.
Модель получает их как `known_facts` и вызывает инструменты только для недостающего. Так даже
небольшая llama3.2 не «забывает» выбранный рейс.

## Архитектура

```
 Телефон (gateway/web)  ──HTTP /api/...──▶  FastAPI (gateway/api)
                                                │
                    ┌───────────────────────────┼───────────────────────────┐
                    ▼                           ▼                           ▼
            ChatAgent (agent/)            Сервисы (services/)         FlightUpdater (ingest/)
            LLMClient → Ollama            FlightService                OpenSkyClient
            ToolRegistry: 4 инструмента   PlaceService                 FlightConverter
              └── вызывают те же сервисы  RoutePlanner (Graph, Dijkstra)      │
                                          InfoService, SourceCatalog          │
                                                │                             │
                                                ▼                             ▼
                                   Репозитории (repositories.py)  ◀──── пишет flights.json
                                                │
                                                ▼
                     data/: airport.json, places.json, graph.json, floors/*.png, info.json, flights.json
```

Правило: файлы читают только репозитории, бизнес-логика живёт только в сервисах, API и ИИ только
вызывают сервисы. Поэтому ИИ и экраны приложения всегда показывают одни и те же данные.

| Папка / файл | Что внутри | Кто отвечает |
|---|---|---|
| `data/` | план терминала, места, граф проходов, справка с источниками, рейсы | 1. Данные |
| `gateway/services/routing.py` | `Graph`, `PathFinder`, `RoutePlanner`: маршрут, остановки по пути, смена этажа | 2. Маршруты |
| `gateway/api/`, `gateway/ingest/`, `run.py` | сервер, загрузка рейсов из OpenSky | 3. Сервер |
| `gateway/agent/` | `ChatAgent`, `OllamaClient`, инструменты, промпт | 4. ИИ |
| `gateway/web/` | мобильный клиент: помощник, рейс, карта, табло | 5. Интерфейс |
| `tests/` | 30 тестов на всё выше | все |

## API

| Запрос | Что возвращает |
|---|---|
| `GET /api/flights?type=&status=&city=&airline=&country=&gate=&q=` | табло с фильтрами |
| `GET /api/flights/{id}` | карточка рейса + `timing` (сколько до посадки) |
| `GET /api/flights/stats`, `POST /api/flights/refresh?source=auto\|opensky\|sample` | сводка, обновление |
| `GET /api/places?category=&q=&floor=&routable=` | места терминала |
| `GET /api/route?to=&to_category=&from_place=\|floor&x&y&via=cafe,toilet&accessible=` | маршрут по этажам |
| `GET /api/info`, `GET /api/info/{topic}` | правила, транспорт, права пассажира — со ссылками |
| `GET /api/airport`, `GET /api/floors/{id}/image` | этажи и картинки планов |
| `POST /api/chat` `{message, context:{flight_id, location_place_id \| floor_id,x,y, needs:["wheelchair"]}}` | ответ ИИ: `reply_text`, `sources`, `flight`, `routes`, `actions`, `ui_flags` |

## Честность данных (это часть питча: «Can I trust this information?»)

* Каждый ответ ИИ показывает источники и дату проверки; источники берутся из результатов
  инструментов, а не из текста модели.
* Рейсы и время — реальные движения из OpenSky за вчера, перенесённые на сегодня. **Выходы, ленты,
  задержки, отмены и время посадки — демо-данные** (поле `simulated_fields` у каждого рейса,
  пометка в интерфейсе). Выходы при этом настоящие: Schengen-рейсы получают выходы 1–7 (этаж 3),
  остальные — 10–13 (этаж 2).
* Карта — схема 2018 года без масштаба, поэтому у маршрутов нет минут и метров. Непроверенные
  проходы используются только с предупреждением.
* Официальный FAQ аэропорта говорит, что аптеки, обменника и камеры хранения нет — это сильнее
  значков на старой карте (`data/info.json`).

## Что дальше

1. Данные: часы работы мест, недостающие входы (аптека-значок, паспортный контроль, выход к такси),
   связь зоны прилёта с выходом на улицу — сейчас из зоны выдачи багажа маршрут к такси не строится.
2. Маршруты: длины в метрах для части проходов → честное время в пути.
3. Рейсы: официальное табло аэропорта вместо симуляции выходов и статусов.
