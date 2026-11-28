"""Flight board: search flights and assess boarding timing."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import datetime
from typing import Any, Callable

from gateway.models import Flight
from gateway.repositories import FlightRepository

RED_ALERT_MINUTES = 15  # highlight when boarding closes in less than this
BOARDING_OPENS_MIN, BOARDING_CLOSES_MIN = 40, 20  # simulated, before expected departure


class StatusPolicy:
    """Derives a live status from the plan (scheduled time, delay, cancelled) and the clock."""

    @staticmethod
    def status(flight: Flight, now: datetime) -> str:
        if flight.live_status or flight.status == "cancelled":
            return flight.status
        left = (flight.expected - now).total_seconds() / 60
        if flight.type == "departure":
            if left < -5:
                return "departed"
            if left <= BOARDING_CLOSES_MIN:
                return "gate_closed"
            if left <= BOARDING_OPENS_MIN:
                return "boarding"
        else:
            if left < 0:
                return "landed"
            if left <= 20:
                return "approaching"
        return "delayed" if flight.delay_minutes else "on_time"


class FlightService:
    def __init__(self, repo: FlightRepository, clock: Callable[[], datetime]):
        self._repo = repo
        self._clock = clock
        self._cache: tuple[float, list[Flight], dict[str, Any]] | None = None

    # -- data -----------------------------------------------------------------
    def _load(self) -> tuple[list[Flight], dict[str, Any]]:
        path = self._repo.file.path
        mtime = path.stat().st_mtime if path.exists() else 0.0
        if self._cache is None or self._cache[0] != mtime:
            document = self._repo.load_document()
            flights = [Flight.from_dict(f) for f in document.get("flights", [])]
            meta = {k: v for k, v in document.items() if k != "flights"}
            self._cache = (mtime, flights, meta)
        return self._cache[1], self._cache[2]

    def meta(self) -> dict[str, Any]:
        return self._load()[1]

    def all(self) -> list[Flight]:
        now = self._clock()
        return [replace(f, status=StatusPolicy.status(f, now)) for f in self._load()[0]]

    def get(self, flight_id: str) -> Flight | None:
        key = flight_id.strip().replace(" ", "").lower()
        return next((f for f in self.all() if f.flight_id.lower() == key), None)

    def search(self, type: str | None = None, status: str | None = None, airline: str | None = None,
               city: str | None = None, country: str | None = None, gate: str | None = None,
               q: str | None = None) -> list[Flight]:
        def has(value: str | None, needle: str | None) -> bool:
            return needle is None or needle.lower() in (value or "").lower()

        result = []
        for f in self.all():
            if type and f.type != type:
                continue
            if status and f.status.lower() != status.lower():
                continue
            if not has(f.airline, airline) or not has(f.country, country):
                continue
            if city and not (has(f.origin, city) or has(f.destination, city)):
                continue
            if gate and (f.gate or "").lower().replace("gate ", "") != gate.lower().replace("gate ", ""):
                continue
            if q and not any(has(v, q) for v in (f.flight_id, f.airline, f.origin, f.destination)):
                continue
            result.append(f)
        return result

    def stats(self) -> dict[str, Any]:
        flights = self.all()
        return {
            "total": len(flights),
            "departures": sum(f.type == "departure" for f in flights),
            "arrivals": sum(f.type == "arrival" for f in flights),
            "by_status": dict(Counter(f.status for f in flights)),
            "by_airline": dict(Counter(f.airline for f in flights).most_common()),
            **self.meta(),
        }

    # -- timing ---------------------------------------------------------------
    def timing(self, flight: Flight) -> dict[str, Any]:
        """Minutes until boarding opens/closes. Boarding times are simulated demo data."""
        now = self._clock()

        def minutes(until: datetime | None) -> int | None:
            return None if until is None else int((until - now).total_seconds() // 60)

        result: dict[str, Any] = {
            "now": now.isoformat(timespec="minutes"),
            "minutes_to_expected": minutes(flight.expected),
            "minutes_to_boarding_start": minutes(flight.boarding_start),
            "minutes_to_boarding_end": minutes(flight.boarding_end),
            "boarding_state": None,
            "highlight_red": None,
            "basis": "Boarding window is estimated: expected departure minus 40 / 20 minutes.",
        }
        if flight.status == "cancelled":
            result.update(boarding_state="cancelled", highlight_red=True)
        elif flight.status == "departed":
            result.update(boarding_state="departed")
        elif flight.type == "departure" and flight.boarding_end is not None:
            to_end, to_start = result["minutes_to_boarding_end"], result["minutes_to_boarding_start"]
            if to_end < 0:
                state = "closed"
            elif to_start <= 0:
                state = "open"
            else:
                state = "not_started"
            result.update(boarding_state=state, highlight_red=to_end < RED_ALERT_MINUTES)
        return result

    def card(self, flight: Flight) -> dict[str, Any]:
        data = flight.to_dict()
        data["timing"] = self.timing(flight)
        return data
