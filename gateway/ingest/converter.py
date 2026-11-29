"""Turns raw OpenSky movements into the flight board used by the app.

Real: call signs, airlines, other airport, times (shifted to today by default).
Simulated (listed in every flight's `simulated_fields`): gates, baggage belts, delays,
cancellations and boarding times. The live status (boarding, departed...) is not stored:
FlightService derives it from the current time on every request.

Gates are always real gates of the selected airport (gateway/ingest/airports.py): Schengen
flights get Schengen gates, others non-Schengen gates. For Bratislava they come from the terminal
map (and from the live bts.aero board when it is enabled); for Copenhagen from the airport's
gate list, linked to the map when it has them.
"""
from __future__ import annotations

import hashlib
import random
import re
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

from gateway.ingest.airports import BRATISLAVA, AirportProfile
from gateway.ingest.bts_board import BoardRow, map_status
from gateway.services.flights import BOARDING_CLOSES_MIN, BOARDING_OPENS_MIN
from gateway.services.places import PlaceService

HOME_ICAO = BRATISLAVA.icao      # kept for backwards compatibility; use converter.profile
HOME_CITY = BRATISLAVA.city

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
    # Old demo airport (set GATEWAY_AIRPORT=EKCH)
    "EKCH": ("Copenhagen", "Denmark"), "EKBI": ("Billund", "Denmark"), "EKAH": ("Aarhus", "Denmark"),
    "EKYT": ("Aalborg", "Denmark"), "EKRN": ("Bornholm", "Denmark"), "EKSB": ("Sønderborg", "Denmark"),
    "EKVG": ("Vágar", "Faroe Islands"), "BGSF": ("Kangerlussuaq", "Greenland"), "BGGH": ("Nuuk", "Greenland"),
    "ESSA": ("Stockholm Arlanda", "Sweden"), "ESGG": ("Gothenburg", "Sweden"), "ENBR": ("Bergen", "Norway"),
    "ENZV": ("Stavanger", "Norway"), "ENVA": ("Trondheim", "Norway"), "EFHK": ("Helsinki", "Finland"),
    "BIKF": ("Reykjavík Keflavík", "Iceland"), "EVRA": ("Riga", "Latvia"), "EYVI": ("Vilnius", "Lithuania"),
    "EETN": ("Tallinn", "Estonia"), "EGLL": ("London Heathrow", "United Kingdom"),
    "EGKK": ("London Gatwick", "United Kingdom"), "EGPH": ("Edinburgh", "United Kingdom"),
    "EHAM": ("Amsterdam", "Netherlands"), "LFPG": ("Paris Charles de Gaulle", "France"),
    "LFPO": ("Paris Orly", "France"), "EDDF": ("Frankfurt", "Germany"), "EDDB": ("Berlin", "Germany"),
    "EDDH": ("Hamburg", "Germany"), "EDDL": ("Düsseldorf", "Germany"), "EDDS": ("Stuttgart", "Germany"),
    "LSZH": ("Zurich", "Switzerland"), "LSGG": ("Geneva", "Switzerland"), "LOWW": ("Vienna", "Austria"),
    "EPWA": ("Warsaw Chopin", "Poland"), "EPKK": ("Kraków", "Poland"), "EPGD": ("Gdańsk", "Poland"),
    "LHBP": ("Budapest", "Hungary"), "LIPZ": ("Venice", "Italy"), "LEMD": ("Madrid", "Spain"),
    "LEPA": ("Palma de Mallorca", "Spain"), "GCLP": ("Gran Canaria", "Spain"), "GCTS": ("Tenerife South", "Spain"),
    "LPPT": ("Lisbon", "Portugal"), "LGIR": ("Heraklion", "Greece"), "LGRP": ("Rhodes", "Greece"),
    "LCLK": ("Larnaca", "Cyprus"), "LTFM": ("Istanbul", "Turkey"), "LTAI": ("Antalya", "Turkey"),
    "LROP": ("Bucharest", "Romania"), "LJLJ": ("Ljubljana", "Slovenia"), "LYBE": ("Belgrade", "Serbia"),
    "OMDB": ("Dubai", "United Arab Emirates"), "OTHH": ("Doha", "Qatar"), "HECA": ("Cairo", "Egypt"),
    "HEGN": ("Hurghada", "Egypt"), "GMMX": ("Marrakesh", "Morocco"),
    "KJFK": ("New York JFK", "United States"), "KEWR": ("Newark", "United States"),
    "KORD": ("Chicago", "United States"), "KLAX": ("Los Angeles", "United States"),
    "KMIA": ("Miami", "United States"), "KIAD": ("Washington Dulles", "United States"),
    "KSEA": ("Seattle", "United States"), "CYYZ": ("Toronto", "Canada"), "RJTT": ("Tokyo Haneda", "Japan"),
    "RJAA": ("Tokyo Narita", "Japan"), "VTBS": ("Bangkok", "Thailand"), "ZBAA": ("Beijing", "China"),
    "ZSPD": ("Shanghai", "China"), "VIDP": ("Delhi", "India"), "WSSS": ("Singapore", "Singapore"),
}

AIRLINES: dict[str, str] = {
    "RYR": "Ryanair", "RUK": "Ryanair UK", "WZZ": "Wizz Air", "WMT": "Wizz Air Malta",
    "PGT": "Pegasus Airlines", "MSC": "Air Cairo", "TVQ": "Smartwings Slovakia",
    "BUL": "Bul Air", "SKY": "Skyline Express",
    "BCS": "European Air Transport (DHL)", "SSG": "Slovak Government Flying Service", "AME": "Spanish Air Force",
    # Old demo airport (set GATEWAY_AIRPORT=EKCH)
    "SAS": "SAS", "SZS": "SAS Connect", "NOZ": "Norwegian", "NSZ": "Norwegian", "NAX": "Norwegian",
    "EZY": "easyJet", "EJU": "easyJet Europe", "EZS": "easyJet Switzerland", "DLH": "Lufthansa", "KLM": "KLM",
    "AFR": "Air France", "BAW": "British Airways", "FIN": "Finnair", "ICE": "Icelandair", "AUA": "Austrian",
    "SWR": "Swiss", "BEL": "Brussels Airlines", "IBE": "Iberia", "VLG": "Vueling", "TAP": "TAP Air Portugal",
    "AEE": "Aegean", "EWG": "Eurowings", "BTI": "airBaltic", "DTR": "DAT", "WIF": "Widerøe",
    "TRA": "Transavia", "TVF": "Transavia France", "UAL": "United Airlines", "DAL": "Delta",
    "GRL": "Air Greenland", "FLI": "Atlantic Airways", "THY": "Turkish Airlines", "UAE": "Emirates",
    "QTR": "Qatar Airways", "LOT": "LOT Polish Airlines", "ETD": "Etihad", "SIA": "Singapore Airlines",
    "THA": "Thai Airways", "CCA": "Air China", "AIC": "Air India", "SXS": "SunExpress",
}

SCHENGEN = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Czech Republic", "Denmark", "Estonia", "Finland", "France",
    "Germany", "Greece", "Hungary", "Iceland", "Italy", "Latvia", "Liechtenstein", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Norway", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain",
    "Sweden", "Switzerland",
}

SIMULATED = ("gate", "belt", "status", "delay_minutes", "boarding_start", "boarding_end")


class FlightConverter:
    def __init__(self, places: PlaceService, tz: tzinfo, profile: AirportProfile = BRATISLAVA):
        self.tz, self.profile = tz, profile
        map_gates = {p.name.lower(): p for p in places.search(category="gate")}
        if profile.gates_from_map:
            # (label, place id) pairs from the terminal map
            self.schengen_gates = [(p.name, p.id) for p in places.gates(schengen=True)]
            self.other_gates = [(p.name, p.id) for p in places.gates(schengen=False)]
        else:
            def link(label: str) -> tuple[str, str | None]:
                place = map_gates.get(f"gate {label}".lower()) or map_gates.get(label.lower())
                return f"Gate {label}", place.id if place else None
            self.schengen_gates = [link(g) for g in profile.gates_schengen]
            self.other_gates = [link(g) for g in profile.gates_non_schengen]
        self.belts = places.belts() if profile.belts_from_map else []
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
                if not callsign or movement.get(ts_field) is None or other == self.profile.icao:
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
                    "origin": self.profile.city if kind == "departure" else city,
                    "destination": city if kind == "departure" else self.profile.city,
                    "country": country, "schengen": schengen,
                    "scheduled": when.isoformat(), "status": "cancelled" if cancelled else "scheduled",
                    "delay_minutes": delay,
                    "simulated_fields": list(SIMULATED), "icao24": movement.get("icao24"),
                    "other_airport_icao": other,
                }
                # When the plane is (or was) on the ground at the end of this flight. For a departure
                # that is OpenSky's lastSeen near the destination; for an arrival, the landing here.
                lands = movement.get("lastSeen") if kind == "departure" else movement[ts_field]
                if lands is not None:
                    landing = datetime.fromtimestamp(lands, tz=timezone.utc).astimezone(self.tz) + shift
                    flight["arrives_at"] = (landing + timedelta(minutes=delay)).replace(second=0, microsecond=0).isoformat()
                if kind == "departure":
                    pool = self.other_gates if schengen is False else self.schengen_gates
                    if pool:
                        label, place_id = rng.choice(pool)
                        flight.update(gate=label, gate_place_id=place_id)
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
            "airport": {"icao": self.profile.icao, "iata": self.profile.iata, "city": self.profile.city},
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
                "origin": self.profile.city, "destination": city, "country": country,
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
