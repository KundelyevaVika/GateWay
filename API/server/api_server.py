import json
from datetime import datetime
from pathlib import Path
from typing import Literal, Optional

import requests
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(
    title="Gateway API",
    description="Рейсы аэропорта Братиславы (LZIB) на основе данных OpenSky + ИИ-ассистент.",
)

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data.json"            # результат convert_flights.py
PROMPT_FILE = BASE_DIR / "prompt.txt"         # системный промпт для ИИ (необязательный файл)

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "llama3.2"

DEFAULT_PROMPT = (
    "Ты — ассистент аэропорта Братиславы (M. R. Štefánik Airport). "
    "Отвечай кратко и только на основе списка рейсов ниже. "
    "Время указано местное (Europe/Bratislava). "
    "Если информации нет в списке — честно скажи, что не знаешь. "
    "Отвечай на том языке, на котором задан вопрос."
)


# ---------- Данные ----------

def load_data() -> dict:
    """Читает data.json и возвращает словарь."""
    if not DATA_FILE.is_file():
        raise HTTPException(status_code=404, detail="data.json not found. Run convert_flights.py first.")
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def load_flights() -> list[dict]:
    return load_data().get("flights", [])


def contains(value: Optional[str], needle: str) -> bool:
    """Поиск подстроки без учёта регистра."""
    return needle.lower() in (value or "").lower()


# ---------- Рейсы ----------

@app.get("/flights")
def get_flights(
    type: Optional[Literal["departure", "arrival"]] = Query(None, description="departure или arrival"),
    status: Optional[str] = Query(None, description="on_time, delayed, boarding, departed, landed, approaching, cancelled"),
    airline: Optional[str] = Query(None, description="Часть названия, например 'ryan'"),
    city: Optional[str] = Query(None, description="Город отправления или назначения, например 'london'"),
    country: Optional[str] = Query(None, description="Страна, например 'Italy'"),
    gate: Optional[str] = Query(None, description="Гейт (B7) или зона (B)"),
):
    """Список рейсов. Все фильтры необязательные и не зависят от регистра."""
    flights = load_flights()
    if type:
        flights = [f for f in flights if f.get("type") == type]
    if status:
        flights = [f for f in flights if (f.get("status") or "").lower() == status.lower()]
    if airline:
        flights = [f for f in flights if contains(f.get("airline"), airline)]
    if city:
        flights = [f for f in flights if contains(f.get("origin"), city) or contains(f.get("destination"), city)]
    if country:
        flights = [f for f in flights if contains(f.get("country"), country)]
    if gate:
        g = gate.upper()
        flights = [f for f in flights if (f.get("gate") or "").upper() == g
                   or (len(g) == 1 and (f.get("gate") or "").upper().startswith(g))]
    return flights


@app.get("/flights/{fid}")
def get_flight(fid: str):
    """Один рейс по flight_id (без учёта регистра), например RYR5889."""
    for f in load_flights():
        if f["flight_id"].lower() == fid.lower():
            return f
    raise HTTPException(status_code=404, detail="Flight not found")


@app.get("/departures")
def get_departures():
    """Все вылеты из Братиславы."""
    return [f for f in load_flights() if f.get("type") == "departure"]


@app.get("/arrivals")
def get_arrivals():
    """Все прилёты в Братиславу."""
    return [f for f in load_flights() if f.get("type") == "arrival"]


@app.get("/stats")
def get_stats():
    """Сводка: сколько рейсов, по статусам, по авиакомпаниям."""
    flights = load_flights()
    by_status: dict[str, int] = {}
    by_airline: dict[str, int] = {}
    for f in flights:
        by_status[f["status"]] = by_status.get(f["status"], 0) + 1
        by_airline[f["airline"]] = by_airline.get(f["airline"], 0) + 1
    data = load_data()
    return {
        "total": len(flights),
        "departures": sum(f.get("type") == "departure" for f in flights),
        "arrivals": sum(f.get("type") == "arrival" for f in flights),
        "by_status": by_status,
        "by_airline": dict(sorted(by_airline.items(), key=lambda x: -x[1])),
        "generated_at": data.get("generated_at"),
    }


# ---------- Обновление данных из OpenSky ----------

@app.post("/refresh")
def refresh():
    """Скачивает вчерашние рейсы из OpenSky и пересобирает data.json (занимает 10–30 секунд)."""
    try:
        # Импорт внутри функции: если opensky_api не установлен, остальной API всё равно работает
        from getFlightAPI import _default_yesterday_interval, fetch_bratislava_flights, save_to_json
        from convert_flights import DEFAULT_INPUT, convert
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"Cannot import fetch/convert scripts: {e}")

    begin, end = _default_yesterday_interval()
    try:
        raw = fetch_bratislava_flights(begin=begin, end=end)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"OpenSky request failed: {e}")
    save_to_json(raw, DEFAULT_INPUT)

    result = convert(raw, shift_to_today=True)
    DATA_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "flights": len(result["flights"]),
        "generated_at": result["generated_at"],
        "warnings": raw.get("warnings", []),
    }


# ---------- ИИ-ассистент ----------

def flights_as_text(flights: list[dict]) -> str:
    """Компактная таблица рейсов для модели (экономит контекст)."""
    lines = ["flight_id | type | airline | from -> to | gate | time | status | delay_min"]
    for f in flights:
        t = datetime.fromisoformat(f["scheduled"]).strftime("%H:%M")
        lines.append(
            f'{f["flight_id"]} | {f.get("type", "")} | {f.get("airline", "")} | '
            f'{f.get("origin", "")} -> {f.get("destination", "")} | {f.get("gate", "")} | '
            f'{t} | {f.get("status", "")} | {f.get("delay_minutes", 0)}'
        )
    return "\n".join(lines)


def system_prompt() -> str:
    if PROMPT_FILE.is_file():
        return PROMPT_FILE.read_text(encoding="utf-8").strip()
    return DEFAULT_PROMPT


@app.post("/ask")
def ask(question: str):
    """Вопрос ИИ-ассистенту про рейсы, например: «Какие рейсы в Лондон задерживаются?»"""
    now = datetime.now().strftime("%H:%M")
    context = (
        f"{system_prompt()}\n\n"
        f"Сейчас {now}.\n"
        f"Рейсы на сегодня:\n{flights_as_text(load_flights())}"
    )
    try:
        r = requests.post(OLLAMA_URL, json={
            "model": OLLAMA_MODEL,
            "messages": [
                {"role": "system", "content": context},
                {"role": "user", "content": question},
            ],
            "stream": False,
            "options": {"num_ctx": 8192},   # чтобы весь список рейсов поместился в память модели
        }, timeout=180)
        r.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"LLM недоступна: {e}")
    return {"answer": r.json()["message"]["content"]}
