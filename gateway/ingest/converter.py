"""Turns raw OpenSky movements into the flight board used by the app.

Real: call signs, airlines, other airport, times (shifted to today by default).
Simulated (listed in every flight's `simulated_fields`): gates, baggage belts, delays,
cancellations and boarding times. The live status (boarding, departed...) is not stored:
FlightService derives it from the current time on every request. Gates are always real gates of the terminal map,
Schengen flights get Schengen gates (floor 3), others get non-Schengen gates (floor 2).
"""
from __future__ import annotations

import hashlib
import random
import re
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

from gateway.ingest.bts_board import BoardRow, map_status
from gateway.services.flights import BOARDING_CLOSES_MIN, BOARDING_OPENS_MIN
from gateway.services.places import PlaceService

HOME_ICAO = "LZIB"
HOME_CITY = "Bratislava"

AIRPORTS: dict[str, tuple[str, str]] = {
    "LZIB": ("Bratislava", "Slovakia"), "LZKZ": ("Košice", "Slovakia"), "LZTT": ("Poprad-Tatry", "Slovakia"),
    "BKPR": ("Pristina", "Kosovo"), "EBBR": ("Brussels", "Belgium"), "EBCI": ("Brussels Charleroi", "Belgium"),
    "EDDM": ("Munich", "Germany"), "EDDP": ("Leipzig", "Germany"), "EDTY": ("Schwäbisch Hall", "Germany"),
    "EGCC": ("Manchester", "United Kingdom"), "EGGW": ("London Luton", "United Kingdom"),
    "EGSS": ("London Stansted", "United Kingdom"), "EHBK": ("Maastricht", "Netherlands"),
    "EIDW": ("Dublin", "Ireland"), "ENGM": ("Oslo", "Norway"), "EPMO": ("Warsaw Modlin", "Poland"),
    "LBSF": ("Sofia", "Bulgaria"), "LCPH": ("Paphos", "Cyprus"), "LDPL": ("Pula", "Croatia"),
    "LDZA": ("Zagreb", "Croatia"), "LEAL": ("Alicante", "Spain"), "LEBL": ("Barcelona", "Spain"),
    "LEMG": ("Málaga", "Spain"), "LETO": ("Madrid Torrejón", "Spain"), "LFMN": ("Nice", "France"),
    "LFSB": ("Basel-Mulhouse", "France"), "LGAV": ("Athens", "Greece"), "LGTS": ("Thessaloniki", "Greece"),
    "LIBD": ("Bari", "Italy"), "LICA": ("Lamezia Terme", "Italy"), "LICJ": ("Palermo", "Italy"),
    "LIMC": ("Milan Malpensa", "Italy"), "LIPO": ("Brescia", "Italy"), "LIRA": ("Rome Ciampino", "Italy"),
    "LIRF": ("Rome Fiumicino", "Italy"), "LJMB": ("Maribor", "Slovenia"), "LKPR": ("Prague", "Czech Republic"),
    "LKTB": ("Brno", "Czech Republic"), "LLBG": ("Tel Aviv", "Israel"), "LMML": ("Malta", "Malta"),
    "LRBV": ("Brașov", "Romania"), "LTFJ": ("Istanbul Sabiha Gökçen", "Turkey"),
    "OMAD": ("Abu Dhabi", "United Arab Emirates"),
}

AIRLINES: dict[str, str] = {
    "RYR": "Ryanair", "RUK": "Ryanair UK", "WZZ": "Wizz Air", "WMT": "Wizz Air Malta",
    "PGT": "Pegasus Airlines", "MSC": "Air Cairo", "TVQ": "Smartwings Slovakia",
    "BCS": "European Air Transport (DHL)", "SSG": "Slovak Government Flying Service", "AME": "Spanish Air Force",
}

SCHENGEN = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Czech Republic", "Denmark", "Estonia", "Finland", "France",
    "Germany", "Greece", "Hungary", "Iceland", "Italy", "Latvia", "Liechtenstein", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Norway", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain",
    "Sweden", "Switzerland",
}

SIMULATED = ("gate", "belt", "status", "delay_minutes", "boarding_start", "boarding_end")


class FlightConverter:
    def __init__(self, places: PlaceService, tz: tzinfo):
        self.tz = tz
        self.schengen_gates = places.gates(schengen=True)
        self.other_gates = places.gates(schengen=False)
        self.belts = places.belts()
        self.gates_by_number = {int(p.number): p for p in places.search(category="gate")
                                if p.number and p.number.isdigit()}

    # -- small lookups ----------------------------------------------------------
    @staticmethod
    def airport(icao: str | None) -> tuple[str, str]:
        if not icao:
            return "Unknown", "Unknown"
        return AIRPORTS.get(icao, (icao, "Unknown"))

    @staticmethod
    def airline(callsign: str) -> str:
        match = re.match(r"^([A-Z]{3})\d", callsign)
        if not match:
            return "Private"
        return AIRLINES.get(match.group(1), f"Other ({match.group(1)})")

    @staticmethod
    def _rng(key: str) -> random.Random:
        return random.Random(int(hashlib.md5(key.encode()).hexdigest()[:8], 16))

    # -- simulation -------------------------------------------------------------
    @staticmethod
    def _plan(rng: random.Random) -> tuple[bool, int]:
        """Simulated disruption for one flight: (cancelled, delay in minutes)."""
        roll = rng.random()
        if roll < 0.05:
            return True, 0
        return False, (rng.choice([10, 15, 20, 30, 45, 60, 90]) if roll < 0.25 else 0)

    # -- conversion -------------------------------------------------------------
    def convert(self, raw: dict[str, Any], now: datetime | None = None, shift_to_today: bool = True) -> dict[str, Any]:
        now = now or datetime.now(self.tz)
        shift = timedelta(0)
        if shift_to_today and raw.get("query", {}).get("begin"):
            source_day = datetime.fromtimestamp(raw["query"]["begin"], tz=timezone.utc).date()
            shift = timedelta(days=(now.date() - source_day).days)

        flights, seen = [], {}
        for kind, key, ts_field, other_field in (
            ("departure", "departures", "firstSeen", "estArrivalAirport"),
            ("arrival", "arrivals", "lastSeen", "estDepartureAirport"),
        ):
            for movement in raw.get(key, []):
                callsign = (movement.get("callsign") or "").strip()
                other = movement.get(other_field)
                if not callsign or movement.get(ts_field) is None or other == HOME_ICAO:
                    continue
                seen[callsign] = seen.get(callsign, 0) + 1
                flight_id = callsign if seen[callsign] == 1 else f"{callsign}-{seen[callsign]}"
                when = (datetime.fromtimestamp(movement[ts_field], tz=timezone.utc).astimezone(self.tz) + shift)
                when = when.replace(second=0, microsecond=0)
                rng = self._rng(f"{flight_id}-{kind}")
                city, country = self.airport(other)
                schengen = None if country == "Unknown" else country in SCHENGEN
                cancelled, delay = self._plan(rng) if shift_to_today else (False, 0)
                flight: dict[str, Any] = {
                    "flight_id": flight_id, "type": kind, "airline": self.airline(callsign),
                    "origin": HOME_CITY if kind == "departure" else city,
                    "destination": city if kind == "departure" else HOME_CITY,
                    "country": country, "schengen": schengen,
                    "scheduled": when.isoformat(), "status": "cancelled" if cancelled else "scheduled",
                    "delay_minutes": delay,
                    "simulated_fields": list(SIMULATED), "icao24": movement.get("icao24"),
                    "other_airport_icao": other,
                }
                if kind == "departure":
                    pool = self.other_gates if schengen is False else self.schengen_gates
                    if pool:
                        gate = rng.choice(pool)
                        flight.update(gate=gate.name, gate_place_id=gate.id)
                    expected = when + timedelta(minutes=delay)
                    flight["boarding_start"] = (expected - timedelta(minutes=BOARDING_OPENS_MIN)).isoformat()
                    flight["boarding_end"] = (expected - timedelta(minutes=BOARDING_CLOSES_MIN)).isoformat()
                elif self.belts:
                    belt = rng.choice(self.belts)
                    label = belt.name.split(" (")[0] + " " + belt.id.rsplit("_", 1)[-1].upper()
                    flight.update(belt=label, belt_place_id=belt.id)
                flights.append(flight)

        flights.sort(key=lambda f: f["scheduled"])
        return {
            "airport": {"icao": HOME_ICAO, "city": HOME_CITY},
            "generated_at": now.isoformat(timespec="seconds"),
            "source": "opensky",
            "simulated": list(SIMULATED),
            "flights": flights,
        }

    # -- official board (bts.aero) -----------------------------------------------
    @staticmethod
    def _city_country(destination: str) -> tuple[str, str]:
        name = destination.replace("-", " ").title()
        key = name.lower()
        for city, country in AIRPORTS.values():
            if city.lower() == key or city.lower().startswith(key.split()[0]):
                return name, country
        return name, "Unknown"

    def from_board(self, rows: list[BoardRow], now: datetime) -> list[dict[str, Any]]:
        """Departures from the airport's own board: real gate, times and status."""
        flights, previous = [], None
        day = now.date()
        for row in rows:
            hh, mm = map(int, row.scheduled.split(":"))
            when = datetime(day.year, day.month, day.day, hh, mm, tzinfo=self.tz)
            if previous and when < previous - timedelta(hours=6):   # board wrapped past midnight
                day = day + timedelta(days=1)
                when += timedelta(days=1)
            previous = when
            expected = when
            if row.expected:
                eh, em = map(int, row.expected.split(":"))
                expected = when.replace(hour=eh, minute=em)
                if expected < when - timedelta(hours=6):
                    expected += timedelta(days=1)
            delay = max(0, int((expected - when).total_seconds() // 60))
            status = map_status(row.raw_status)
            city, country = self._city_country(row.destination)
            gate = self.gates_by_number.get(row.gate) if row.gate else None
            flights.append({
                "flight_id": row.flight_id, "type": "departure", "airline": row.airline or "Unknown",
                "origin": HOME_CITY, "destination": city, "country": country,
                "schengen": None if country == "Unknown" else country in SCHENGEN,
                "scheduled": when.isoformat(), "delay_minutes": delay,
                "status": status or "scheduled", "live_status": status is not None,
                "board_status": row.raw_status,
                "gate": f"Gate {row.gate}" if row.gate else None,
                "gate_place_id": gate.id if gate else None,
                "boarding_start": (expected - timedelta(minutes=BOARDING_OPENS_MIN)).isoformat(),
                "boarding_end": (expected - timedelta(minutes=BOARDING_CLOSES_MIN)).isoformat(),
                "simulated_fields": ["boarding_start", "boarding_end"] + ([] if status else ["status"]),
            })
        return flights
