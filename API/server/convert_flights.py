"""
Конвертер: bratislava_flights.json (OpenSky) -> data.json (формат нашего API).

Запуск:
    python convert_flights.py                 # даты сдвигаются на сегодня, статусы считаются от текущего времени
    python convert_flights.py --keep-dates    # оставить реальные даты (все рейсы будут departed/landed)
    python convert_flights.py --input X.json --output Y.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = BASE_DIR / "bratislava_flights.json"
DEFAULT_OUTPUT = BASE_DIR / "data.json"

HOME_ICAO = "LZIB"
HOME_CITY = "Bratislava"

# Часовой пояс Братиславы. На Windows zoneinfo может не работать без пакета tzdata,
# тогда используем фиксированный UTC+1 (зимнее время).
try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("Europe/Bratislava")
except Exception:
    LOCAL_TZ = timezone(timedelta(hours=1))

# ICAO-код аэропорта -> (город, страна)
AIRPORTS: dict[str, tuple[str, str]] = {
    "LZIB": ("Bratislava", "Slovakia"),
    "LZKZ": ("Košice", "Slovakia"),
    "LZTT": ("Poprad-Tatry", "Slovakia"),
    "BKPR": ("Pristina", "Kosovo"),
    "EBBR": ("Brussels", "Belgium"),
    "EBCI": ("Brussels Charleroi", "Belgium"),
    "EDDM": ("Munich", "Germany"),
    "EDDP": ("Leipzig", "Germany"),
    "EDTY": ("Schwäbisch Hall", "Germany"),
    "EGCC": ("Manchester", "United Kingdom"),
    "EGGW": ("London Luton", "United Kingdom"),
    "EGSS": ("London Stansted", "United Kingdom"),
    "EHBK": ("Maastricht", "Netherlands"),
    "EIDW": ("Dublin", "Ireland"),
    "ENGM": ("Oslo", "Norway"),
    "EPMO": ("Warsaw Modlin", "Poland"),
    "LBSF": ("Sofia", "Bulgaria"),
    "LCPH": ("Paphos", "Cyprus"),
    "LDPL": ("Pula", "Croatia"),
    "LDZA": ("Zagreb", "Croatia"),
    "LEAL": ("Alicante", "Spain"),
    "LEBL": ("Barcelona", "Spain"),
    "LEMG": ("Málaga", "Spain"),
    "LETO": ("Madrid Torrejón", "Spain"),
    "LFMN": ("Nice", "France"),
    "LFSB": ("Basel-Mulhouse", "France"),
    "LGAV": ("Athens", "Greece"),
    "LGTS": ("Thessaloniki", "Greece"),
    "LIBD": ("Bari", "Italy"),
    "LICA": ("Lamezia Terme", "Italy"),
    "LICJ": ("Palermo", "Italy"),
    "LIMC": ("Milan Malpensa", "Italy"),
    "LIPO": ("Brescia", "Italy"),
    "LIRA": ("Rome Ciampino", "Italy"),
    "LIRF": ("Rome Fiumicino", "Italy"),
    "LJMB": ("Maribor", "Slovenia"),
    "LKPR": ("Prague", "Czech Republic"),
    "LKTB": ("Brno", "Czech Republic"),
    "LLBG": ("Tel Aviv", "Israel"),
    "LMML": ("Malta", "Malta"),
    "LRBV": ("Brașov", "Romania"),
    "LTFJ": ("Istanbul Sabiha Gökçen", "Turkey"),
    "OMAD": ("Abu Dhabi", "United Arab Emirates"),
}

# Префикс позывного (ICAO-код авиакомпании) -> название
AIRLINES: dict[str, str] = {
    "RYR": "Ryanair",
    "RUK": "Ryanair UK",
    "WZZ": "Wizz Air",
    "WMT": "Wizz Air Malta",
    "PGT": "Pegasus Airlines",
    "MSC": "Air Cairo",
    "TVQ": "Smartwings Slovakia",
    "BCS": "European Air Transport (DHL)",
    "SSG": "Slovak Government Flying Service",
    "AME": "Spanish Air Force",
}


def airport_info(icao: str | None) -> tuple[str, str]:
    if not icao:
        return "Unknown", "Unknown"
    return AIRPORTS.get(icao, (icao, "Unknown"))


def airline_name(callsign: str) -> str:
    m = re.match(r"^([A-Z]{3})\d", callsign)
    if not m:
        return "Private"  # регистрационный номер (N5031T, DCSEB и т.п.) — частный самолёт
    prefix = m.group(1)
    return AIRLINES.get(prefix, f"Other ({prefix})")


def stable_rng(key: str) -> random.Random:
    """Генератор случайных чисел, одинаковый для одного и того же рейса при каждом запуске."""
    seed = int(hashlib.md5(key.encode()).hexdigest()[:8], 16)
    return random.Random(seed)


def pick_gate(rng: random.Random, kind: str) -> str:
    # Вылеты — зоны A/B/C, прилёты — зона D
    zone = rng.choice("ABC") if kind == "departure" else "D"
    return f"{zone}{rng.randint(1, 15)}"


def make_status(kind: str, when: datetime, now: datetime, rng: random.Random) -> tuple[str, int]:
    """Возвращает (status, delay_minutes) по времени рейса относительно текущего момента."""
    r = rng.random()
    if when > now and r < 0.05:
        return "cancelled", 0
    delay = rng.choice([10, 15, 20, 30, 45, 60]) if r < 0.25 else 0
    actual = when + timedelta(minutes=delay)
    minutes_left = (actual - now).total_seconds() / 60

    if kind == "departure":
        if minutes_left < -5:
            return "departed", delay
        if minutes_left <= 35:
            return "boarding", delay
    else:
        if minutes_left < 0:
            return "landed", delay
        if minutes_left <= 20:
            return "approaching", delay
    return ("delayed" if delay else "on_time"), delay


def convert(src: dict[str, Any], shift_to_today: bool) -> dict[str, Any]:
    now = datetime.now(LOCAL_TZ)

    # Насколько сдвигать даты: из дня запроса OpenSky -> в сегодня
    shift = timedelta(0)
    if shift_to_today:
        src_day = datetime.fromtimestamp(src["query"]["begin"], tz=timezone.utc).date()
        shift = timedelta(days=(now.date() - src_day).days)

    flights: list[dict[str, Any]] = []
    seen_ids: dict[str, int] = {}

    for kind, key, ts_field, other_field in (
        ("departure", "departures", "firstSeen", "estArrivalAirport"),
        ("arrival", "arrivals", "lastSeen", "estDepartureAirport"),
    ):
        for f in src.get(key, []):
            callsign = (f.get("callsign") or "").strip()
            ts = f.get(ts_field)
            if not callsign or ts is None:
                continue
            other = f.get(other_field)
            if other == HOME_ICAO:
                continue  # круг над аэропортом (вылетел и сел в Братиславе) — не рейс

            # Уникальный flight_id: один позывной может встретиться дважды
            fid = callsign
            seen_ids[fid] = seen_ids.get(fid, 0) + 1
            if seen_ids[fid] > 1:
                fid = f"{callsign}-{seen_ids[fid]}"

            when = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(LOCAL_TZ) + shift
            when = when.replace(second=0, microsecond=0)
            rng = stable_rng(f"{fid}-{kind}")
            city, country = airport_info(other)

            if shift_to_today:
                status, delay = make_status(kind, when, now, rng)
            else:
                status, delay = ("departed" if kind == "departure" else "landed"), 0

            flights.append({
                "flight_id": fid,
                "type": kind,                                   # departure / arrival
                "airline": airline_name(callsign),
                "origin": HOME_CITY if kind == "departure" else city,
                "destination": city if kind == "departure" else HOME_CITY,
                "country": country,                             # страна «другого» аэропорта
                "gate": pick_gate(rng, kind),
                "scheduled": when.isoformat(),
                "status": status,
                "delay_minutes": delay,
                "icao24": f.get("icao24"),
                "other_airport_icao": other,
            })

    flights.sort(key=lambda x: x["scheduled"])
    return {
        "airport": {"icao": HOME_ICAO, "city": HOME_CITY},
        "generated_at": now.isoformat(timespec="seconds"),
        "source": "OpenSky Network (gates/statuses are simulated)",
        "flights": flights,
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Convert OpenSky bratislava_flights.json to API data.json")
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--keep-dates", action="store_true",
                   help="Не сдвигать даты на сегодня (все рейсы будут в прошлом).")
    args = p.parse_args()

    src = json.loads(args.input.read_text(encoding="utf-8"))
    result = convert(src, shift_to_today=not args.keep_dates)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    flights = result["flights"]
    deps = sum(f["type"] == "departure" for f in flights)
    statuses: dict[str, int] = {}
    for f in flights:
        statuses[f["status"]] = statuses.get(f["status"], 0) + 1
    print(f"Flights: {len(flights)} (departures: {deps}, arrivals: {len(flights) - deps})")
    print(f"Statuses: {statuses}")
    print(f"Saved to: {args.output}")


if __name__ == "__main__":
    main()
