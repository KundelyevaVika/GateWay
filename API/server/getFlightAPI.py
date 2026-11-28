from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from opensky_api import FlightData, OpenSkyApi, StateVector, TokenManager

BRATISLAVA_ICAO = "LZIB"

BRATISLAVA_BBOX = (47.95, 48.35, 16.90, 17.55)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CREDENTIALS_FILE = BASE_DIR / "credentials.json"
DEFAULT_OUTPUT_FILE = BASE_DIR / "bratislava_flights.json"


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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch Bratislava Airport (LZIB) flights from OpenSky API and save to JSON."
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Target UTC date in YYYY-MM-DD format (defaults to yesterday UTC).",
    )
    parser.add_argument(
        "--begin",
        type=int,
        default=None,
        help="Interval start as Unix timestamp in seconds.",
    )
    parser.add_argument(
        "--end",
        type=int,
        default=None,
        help="Interval end as Unix timestamp in seconds.",
    )
    parser.add_argument(
        "--credentials",
        type=Path,
        default=DEFAULT_CREDENTIALS_FILE,
        help=f"Path to OAuth2 credentials JSON file (default: {DEFAULT_CREDENTIALS_FILE.name}).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_FILE,
        help=f"Path to output JSON file (default: {DEFAULT_OUTPUT_FILE.name}).",
    )
    parser.add_argument(
        "--no-live",
        action="store_true",
        help="Skip fetching live aircraft state vectors (get_states) around Bratislava.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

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
    saved_path = save_to_json(data, args.output)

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
    print(f"Saved JSON to: {saved_path}")


if __name__ == "__main__":
    main()
