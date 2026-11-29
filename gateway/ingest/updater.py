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
"""
from __future__ import annotations

import argparse
from datetime import datetime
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

        # If the live bts.aero board already provided both departures and arrivals, no historical fallback needed
        if board_flights and any(f["type"] == "arrival" for f in board_flights):
            now_dt = self.clock()
            document = {
                "airport": {
                    "icao": self.converter.profile.icao,
                    "iata": self.converter.profile.iata,
                    "city": self.converter.profile.city,
                },
                "generated_at": now_dt.isoformat(timespec="seconds"),
                "source": "bts.aero live departures & arrivals board",
                "simulated": ["boarding_start", "boarding_end", "belt"],
                "flights": sorted(board_flights, key=lambda f: f["scheduled"]),
            }
            self.repo.save_document(document)
            flights = document["flights"]
            return {
                "source": "bts",
                "flights": len(flights),
                "departures": sum(f["type"] == "departure" for f in flights),
                "generated_at": document["generated_at"],
                "warnings": warnings,
            }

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
        self.repo.save_document(document)
        flights = document["flights"]
        return {"source": used, "flights": len(flights),
                "departures": sum(f["type"] == "departure" for f in flights),
                "generated_at": document["generated_at"], "warnings": warnings}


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
          f"(departures {result['departures']}) | saved at {result['generated_at']}")
    for warning in result["warnings"]:
        print("[!]", warning)


if __name__ == "__main__":
    main()
