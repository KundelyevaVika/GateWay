"""
Рейсы аэропорта Братиславы (LZIB): загрузка из OpenSky + конвертация в формат API.

Скачивает прилёты/вылеты из OpenSky и сразу сохраняет готовый data.json
(формат, который читает api_server.py). Сырые данные по умолчанию не сохраняются.

Запуск:
    python getFlightAPI.py                    # вчерашний день -> data.json
    python getFlightAPI.py --date 2026-11-27  # конкретный день (UTC)
    python getFlightAPI.py --keep-dates       # не сдвигать даты на сегодня
    python getFlightAPI.py --save-raw         # дополнительно сохранить сырые данные OpenSky (bratislava_flights.json)
    python getFlightAPI.py --convert-only     # не скачивать, пересобрать data.json из ранее сохранённого bratislava_flights.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # только для подсказок типов; сама библиотека импортируется при запросе
    from opensky_api import FlightData, OpenSkyApi, StateVector


BRATISLAVA_ICAO = "LZIB"

BRATISLAVA_BBOX = (47.95, 48.35, 16.90, 17.55)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CREDENTIALS_FILE = BASE_DIR / "credentials.json"
DEFAULT_OUTPUT_FILE = BASE_DIR / "bratislava_flights.json"   # сырые данные OpenSky
DEFAULT_DATA_FILE = BASE_DIR / "data.json"                  # готовые данные для API


def _ts_to_iso(ts: int | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def flight_to_dict(flight: FlightData) -> dict[str, Any]:
    raw_callsign = getattr(flight, "callsign", None)
    first_seen = getattr(flight, "firstSeen", None)
    last_seen = getattr(flight, "lastSeen", None)

    return {
        "icao24": flight.icao24,
        "callsign": raw_callsign.strip() if isinstance(raw_callsign, str) else None,
        "firstSeen": first_seen,
        "firstSeenUtc": _ts_to_iso(first_seen),
        "estDepartureAirport": flight.estDepartureAirport,
        "lastSeen": last_seen,
        "lastSeenUtc": _ts_to_iso(last_seen),
        "estArrivalAirport": flight.estArrivalAirport,
        "estDepartureAirportHorizDistance": flight.estDepartureAirportHorizDistance,
        "estDepartureAirportVertDistance": flight.estDepartureAirportVertDistance,
        "estArrivalAirportHorizDistance": flight.estArrivalAirportHorizDistance,
        "estArrivalAirportVertDistance": flight.estArrivalAirportVertDistance,
        "departureAirportCandidatesCount": flight.departureAirportCandidatesCount,
        "arrivalAirportCandidatesCount": flight.arrivalAirportCandidatesCount,
    }


def state_to_dict(state: StateVector) -> dict[str, Any]:
    raw_callsign = getattr(state, "callsign", None)
    return {
        "icao24": state.icao24,
        "callsign": raw_callsign.strip() if isinstance(raw_callsign, str) else None,
        "origin_country": state.origin_country,
        "time_position": state.time_position,
        "time_position_utc": _ts_to_iso(state.time_position),
        "last_contact": state.last_contact,
        "last_contact_utc": _ts_to_iso(state.last_contact),
        "longitude": state.longitude,
        "latitude": state.latitude,
        "baro_altitude": state.baro_altitude,
        "geo_altitude": state.geo_altitude,
        "on_ground": state.on_ground,
        "velocity": state.velocity,
        "true_track": state.true_track,
        "vertical_rate": state.vertical_rate,
        "squawk": state.squawk,
        "spi": state.spi,
        "position_source": state.position_source,
        "category": state.category,
    }


def iter_utc_day_intervals(begin: int, end: int) -> list[tuple[int, int]]:
    if begin >= end:
        raise ValueError("The 'end' timestamp must be strictly greater than 'begin'.")

    chunks: list[tuple[int, int]] = []
    current = begin
    while current < end:
        dt = datetime.fromtimestamp(current, tz=timezone.utc)
        next_midnight = datetime(
            dt.year, dt.month, dt.day, tzinfo=timezone.utc
        ) + timedelta(days=1)
        chunk_end = min(end, int(next_midnight.timestamp()) - 1)
        if chunk_end > current:
            chunks.append((current, chunk_end))
        current = int(next_midnight.timestamp())
    return chunks


def create_opensky_client(
    credentials_path: Path | None = DEFAULT_CREDENTIALS_FILE,
    client_id: str | None = None,
    client_secret: str | None = None,
) -> tuple[OpenSkyApi, bool]:
    from opensky_api import OpenSkyApi, TokenManager

    cid = client_id or os.getenv("OPENSKY_CLIENT_ID")
    csecret = client_secret or os.getenv("OPENSKY_CLIENT_SECRET")

    if cid and csecret:
        return OpenSkyApi(client_id=cid, client_secret=csecret), True

    if credentials_path and credentials_path.is_file():
        tm = TokenManager.from_json_file(str(credentials_path))
        return OpenSkyApi(token_manager=tm), True

    return OpenSkyApi(), False


def fetch_bratislava_flights(
    begin: int,
    end: int,
    airport: str = BRATISLAVA_ICAO,
    credentials_path: Path | None = DEFAULT_CREDENTIALS_FILE,
    client_id: str | None = None,
    client_secret: str | None = None,
    include_live_states: bool = True,
) -> dict[str, Any]:
    api, is_authenticated = create_opensky_client(
        credentials_path=credentials_path,
        client_id=client_id,
        client_secret=client_secret,
    )

    arrivals_list: list[dict[str, Any]] = []
    departures_list: list[dict[str, Any]] = []
    live_states_list: list[dict[str, Any]] = []
    warnings: list[str] = []

    if not is_authenticated:
        warnings.append(
            "OAuth2 credentials not found (credentials.json or OPENSKY_CLIENT_ID / "
            "OPENSKY_CLIENT_SECRET). OpenSky requires authentication for "
            "get_arrivals_by_airport and get_departures_by_airport (anonymous requests "
            "receive HTTP 403)."
        )

    with api:
        for chunk_begin, chunk_end in iter_utc_day_intervals(begin, end):
            arrivals = api.get_arrivals_by_airport(airport, chunk_begin, chunk_end)
            if arrivals is None:
                warnings.append(
                    f"Failed to retrieve arrivals for {airport} in interval "
                    f"[{_ts_to_iso(chunk_begin)} .. {_ts_to_iso(chunk_end)}]."
                )
            else:
                arrivals_list.extend(flight_to_dict(f) for f in arrivals)

            departures = api.get_departures_by_airport(airport, chunk_begin, chunk_end)
            if departures is None:
                warnings.append(
                    f"Failed to retrieve departures for {airport} in interval "
                    f"[{_ts_to_iso(chunk_begin)} .. {_ts_to_iso(chunk_end)}]."
                )
            else:
                departures_list.extend(flight_to_dict(f) for f in departures)

        live_timestamp: int | None = None
        if include_live_states:
            states_resp = api.get_states(bbox=BRATISLAVA_BBOX)
            if states_resp is not None:
                live_timestamp = states_resp.time
                live_states_list = [state_to_dict(s) for s in states_resp.states]
            else:
                warnings.append(
                    "Failed to retrieve live state vectors (get_states) for the Bratislava area."
                )

    result: dict[str, Any] = {
        "airport": {
            "icao": airport,
            "name": "M. R. Štefánik Airport (Bratislava)",
            "bbox": {
                "min_latitude": BRATISLAVA_BBOX[0],
                "max_latitude": BRATISLAVA_BBOX[1],
                "min_longitude": BRATISLAVA_BBOX[2],
                "max_longitude": BRATISLAVA_BBOX[3],
            },
        },
        "query": {
            "authenticated": is_authenticated,
            "fetchedAtUtc": datetime.now(timezone.utc).isoformat(),
            "begin": begin,
            "beginUtc": _ts_to_iso(begin),
            "end": end,
            "endUtc": _ts_to_iso(end),
        },
        "summary": {
            "arrivalsCount": len(arrivals_list),
            "departuresCount": len(departures_list),
            "liveAircraftInAreaCount": len(live_states_list),
        },
        "arrivals": arrivals_list,
        "departures": departures_list,
    }

    if include_live_states:
        result["liveStates"] = {
            "time": live_timestamp,
            "timeUtc": _ts_to_iso(live_timestamp),
            "aircraft": live_states_list,
        }

    if warnings:
        result["warnings"] = warnings

    return result


def save_to_json(data: dict[str, Any], output_path: Path = DEFAULT_OUTPUT_FILE) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return output_path


def _default_yesterday_interval() -> tuple[int, int]:
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    start_dt = datetime(yesterday.year, yesterday.month, yesterday.day, 0, 0, 0, tzinfo=timezone.utc)
    end_dt = datetime(yesterday.year, yesterday.month, yesterday.day, 23, 59, 59, tzinfo=timezone.utc)
    return int(start_dt.timestamp()), int(end_dt.timestamp())


# =====================================================================
#   Конвертер: сырые данные OpenSky -> формат API (data.json)
# =====================================================================

HOME_ICAO = BRATISLAVA_ICAO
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch Bratislava Airport (LZIB) flights from OpenSky and convert them to API data.json."
    )
    parser.add_argument("--date", type=str, default=None,
                        help="Target UTC date in YYYY-MM-DD format (defaults to yesterday UTC).")
    parser.add_argument("--begin", type=int, default=None, help="Interval start as Unix timestamp in seconds.")
    parser.add_argument("--end", type=int, default=None, help="Interval end as Unix timestamp in seconds.")
    parser.add_argument("--credentials", type=Path, default=DEFAULT_CREDENTIALS_FILE,
                        help=f"Path to OAuth2 credentials JSON file (default: {DEFAULT_CREDENTIALS_FILE.name}).")
    parser.add_argument("--save-raw", action="store_true",
                        help=f"Also save raw OpenSky data to {DEFAULT_OUTPUT_FILE.name}.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_FILE,
                        help=f"Raw OpenSky JSON file for --save-raw / --convert-only (default: {DEFAULT_OUTPUT_FILE.name}).")
    parser.add_argument("--data-output", type=Path, default=DEFAULT_DATA_FILE,
                        help=f"Converted API data file (default: {DEFAULT_DATA_FILE.name}).")
    parser.add_argument("--no-live", action="store_true",
                        help="Skip fetching live aircraft state vectors (get_states) around Bratislava.")
    parser.add_argument("--convert-only", action="store_true",
                        help="Do not fetch; rebuild data.json from the existing raw file.")
    parser.add_argument("--keep-dates", action="store_true",
                        help="Do not shift dates to today (all flights will be in the past).")
    return parser.parse_args()


def print_convert_summary(result: dict[str, Any], path: Path) -> None:
    flights = result["flights"]
    deps = sum(f["type"] == "departure" for f in flights)
    statuses: dict[str, int] = {}
    for f in flights:
        statuses[f["status"]] = statuses.get(f["status"], 0) + 1
    print(f"Converted flights: {len(flights)} (departures: {deps}, arrivals: {len(flights) - deps})")
    print(f"Statuses: {statuses}")
    print(f"Saved API data to: {path}")


def main() -> None:
    args = parse_args()

    if args.convert_only:
        if not args.output.is_file():
            raise SystemExit(f"Raw file not found: {args.output}. Run once with --save-raw first.")
        data = json.loads(args.output.read_text(encoding="utf-8"))
    else:
        if args.begin is not None and args.end is not None:
            begin, end = args.begin, args.end
        elif args.date is not None:
            dt = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            begin = int(dt.timestamp())
            end = int((dt + timedelta(days=1) - timedelta(seconds=1)).timestamp())
        else:
            begin, end = _default_yesterday_interval()

        data = fetch_bratislava_flights(
            begin=begin,
            end=end,
            airport=BRATISLAVA_ICAO,
            credentials_path=args.credentials,
            include_live_states=not args.no_live,
        )

        print(f"Airport: {BRATISLAVA_ICAO} (Bratislava)")
        print(f"UTC interval: {data['query']['beginUtc']} -> {data['query']['endUtc']}")
        print(f"OAuth2 authenticated: {'Yes' if data['query']['authenticated'] else 'No (anonymous mode)'}")
        print(f"Arrivals found:   {data['summary']['arrivalsCount']}")
        print(f"Departures found: {data['summary']['departuresCount']}")
        if not args.no_live:
            print(f"Live aircraft in Bratislava area: {data['summary']['liveAircraftInAreaCount']}")
        if "warnings" in data:
            for warning in data["warnings"]:
                print(f"[!] {warning}")
        if args.save_raw:
            print(f"Saved raw JSON to: {save_to_json(data, args.output)}")

    result = convert(data, shift_to_today=not args.keep_dates)
    save_to_json(result, args.data_output)
    print_convert_summary(result, args.data_output)


if __name__ == "__main__":
    main()
