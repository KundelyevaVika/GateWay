"""Keeps data/flights.json fresh.

Run by hand:   python -m gateway.ingest.updater [--source auto|opensky|sample|bts]
The server calls FlightUpdater.ensure_fresh() on start-up and, when the official
board is enabled (GATEWAY_BTS_BOARD=1), every few minutes in the background.

Sources:
  opensky - yesterday's real movements from OpenSky, shifted to today (needs credentials.json)
  sample  - a recorded OpenSky day (data/opensky_sample.json); works offline
  bts     - departures from the official bts.aero board (real gates and statuses)
            + arrivals from opensky/sample
  auto    - bts if enabled, then opensky if credentials exist, else sample; every failure falls back

Flights of earlier days in the previous file that have not landed yet (late departures still in the
air, delayed arrivals) are carried over into the new file, so a restart or a new day never drops a
flight a passenger may still follow.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from gateway.ingest.bts_board import BtsBoardClient, BtsBoardError
from gateway.ingest.converter import FlightConverter
from gateway.ingest.opensky import OpenSkyClient, OpenSkyError
from gateway.repositories import FlightRepository, JsonFile


class FlightUpdater:
    def __init__(self, repo: FlightRepository, converter: FlightConverter, client: OpenSkyClient,
                 sample_path: Path, clock: Callable[[], datetime],
                 board: BtsBoardClient | None = None, board_refresh_minutes: int = 5):
        self.repo, self.converter, self.client = repo, converter, client
        self.sample_path, self.clock = sample_path, clock
        self.board, self.board_refresh_minutes = board, board_refresh_minutes

    def is_fresh(self) -> bool:
        document = self.repo.load_document()
        generated = document.get("generated_at")
        if not generated or (document.get("airport") or {}).get("icao") != self.converter.profile.icao:
            return False                                   # empty, or made for another airport
        age = self.clock() - datetime.fromisoformat(generated)
        if self.board is not None:          # live board: refresh every few minutes
            return age.total_seconds() < self.board_refresh_minutes * 60
        return datetime.fromisoformat(generated).date() == self.clock().date()

    def ensure_fresh(self) -> dict[str, Any] | None:
        return None if self.is_fresh() else self.update("auto")

    def update(self, source: str = "auto", save_sample: bool = False) -> dict[str, Any]:
        """source: 'auto' | 'opensky' | 'sample' | 'bts' (see module docstring)."""
        warnings: list[str] = []
        board_flights: list[dict[str, Any]] | None = None
        if source == "bts" and not self.converter.profile.has_bts_board:
            raise BtsBoardError(f"The official board source exists only for Bratislava, "
                                f"not for {self.converter.profile.icao}")
        if source == "bts" or (source == "auto" and self.board is not None):
            try:
                board = self.board or BtsBoardClient()
                board_flights = self.converter.from_board(board.fetch(), now=self.clock())
            except BtsBoardError as exc:
                if source == "bts":
                    raise
                warnings.append(f"Airport board unavailable, gates and statuses are simulated: {exc}")
            source = "auto"
        raw, used = None, source
        if source in ("auto", "opensky"):
            if self.client.has_credentials:
                try:
                    raw = self.client.fetch(self.converter.profile.icao, *OpenSkyClient.yesterday_utc())
                    used = "opensky"
                except OpenSkyError as exc:
                    if source == "opensky":
                        raise
                    warnings.append(f"OpenSky failed, using the recorded sample: {exc}")
            elif source == "opensky":
                raise OpenSkyError("No OpenSky credentials: put credentials.json in the project root")
        if raw is None:
            if not self.sample_path.is_file():
                raise OpenSkyError(
                    f"No flights for {self.converter.profile.icao}: no OpenSky credentials/connection and no "
                    f"recorded sample ({self.sample_path.name}). Put credentials.json in the project root and run "
                    f"`python -m gateway.ingest.updater --source opensky --save-sample`.")
            raw, used = JsonFile(self.sample_path).read(), "sample"
        elif save_sample:
            JsonFile(self.sample_path).write(raw)
            warnings.append(f"Saved this OpenSky day as the offline sample: {self.sample_path}")

        document = self.converter.convert(raw, now=self.clock(), shift_to_today=True)
        document["source"] = f"opensky ({'live request' if used == 'opensky' else 'recorded sample'})"
        if board_flights:
            arrivals = [f for f in document["flights"] if f["type"] == "arrival"]
            document["flights"] = sorted(arrivals + board_flights, key=lambda f: f["scheduled"])
            document["source"] = f"bts.aero departures board + {document['source']} arrivals"
            document["simulated"] = ["boarding_start", "boarding_end", "belt", "arrival status", "arrival delay"]
            used = f"bts+{used}"
        carried = self.carry_over(self.repo.load_document(), document["flights"])
        if carried:
            document["flights"] = sorted(document["flights"] + carried, key=lambda f: f["scheduled"])
            document["carried_over"] = len(carried)
        self.repo.save_document(document)
        flights = document["flights"]
        return {"source": used, "flights": len(flights),
                "departures": sum(f["type"] == "departure" for f in flights),
                "carried_over": len(carried),
                "generated_at": document["generated_at"], "warnings": warnings}

    # Departures saved before `arrives_at` existed (or taken from the official board) have no
    # landing time: count them as flying for this long after take-off.
    UNKNOWN_FLIGHT_TIME = timedelta(hours=4)

    def landing_time(self, flight: dict[str, Any]) -> datetime:
        if flight.get("arrives_at"):
            return datetime.fromisoformat(flight["arrives_at"])
        expected = datetime.fromisoformat(flight["scheduled"]) + timedelta(minutes=flight.get("delay_minutes") or 0)
        return expected if flight["type"] == "arrival" else expected + self.UNKNOWN_FLIGHT_TIME

    def carry_over(self, previous: dict[str, Any], new_flights: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Flights of earlier days from the previous file that have not landed yet.
        Today's flights always come from the new download, so they are never doubled."""
        if (previous.get("airport") or {}).get("icao") != self.converter.profile.icao:
            return []                                    # another airport: nothing to keep
        now = self.clock()
        known = {(f["flight_id"], f["scheduled"]) for f in new_flights}
        used_ids = {f["flight_id"] for f in new_flights}
        kept = []
        for flight in previous.get("flights", []):
            if flight.get("status") == "cancelled" or (flight["flight_id"], flight["scheduled"]) in known:
                continue
            try:
                if datetime.fromisoformat(flight["scheduled"]).date() >= now.date():
                    continue                             # today's flights: the new download has them
                if self.landing_time(flight) <= now:
                    continue                             # already landed: not interesting any more
            except (KeyError, ValueError):
                continue
            flight = dict(flight, carried_over=True)
            if flight["flight_id"] in used_ids:          # same flight number today: keep both apart
                day = datetime.fromisoformat(flight["scheduled"]).strftime("%d%m")
                flight["flight_id"] = f"{flight['flight_id'].split('@')[0]}@{day}"
            used_ids.add(flight["flight_id"])
            kept.append(flight)
        return kept


def main() -> None:
    from gateway.api.container import Container
    from gateway.config import Settings

    parser = argparse.ArgumentParser(description="Refresh data/flights.json")
    parser.add_argument("--source", choices=["auto", "opensky", "sample", "bts"], default="auto")
    parser.add_argument("--save-sample", action="store_true",
                        help="Keep the downloaded OpenSky day as the offline sample for this airport")
    args = parser.parse_args()
    container = Container(Settings.from_env())
    print(f"Airport: {container.airport.name} ({container.airport.icao})")
    result = container.flight_updater.update(args.source, save_sample=args.save_sample)
    print(f"Source: {result['source']} | flights: {result['flights']} "
          f"(departures {result['departures']}, kept from before {result['carried_over']}) "
          f"| saved at {result['generated_at']}")
    for warning in result["warnings"]:
        print("[!]", warning)


if __name__ == "__main__":
    main()
