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
from gateway.ingest.converter import HOME_ICAO, FlightConverter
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
        generated = self.repo.load_document().get("generated_at")
        if not generated:
            return False
        age = self.clock() - datetime.fromisoformat(generated)
        if self.board is not None:          # live board: refresh every few minutes
            return age.total_seconds() < self.board_refresh_minutes * 60
        return datetime.fromisoformat(generated).date() == self.clock().date()

    def ensure_fresh(self) -> dict[str, Any] | None:
        return None if self.is_fresh() else self.update("auto")

    def update(self, source: str = "auto") -> dict[str, Any]:
        """source: 'auto' | 'opensky' | 'sample' | 'bts' (see module docstring)."""
        warnings: list[str] = []
        board_flights: list[dict[str, Any]] | None = None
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
                    raw = self.client.fetch(HOME_ICAO, *OpenSkyClient.yesterday_utc())
                    used = "opensky"
                except OpenSkyError as exc:
                    if source == "opensky":
                        raise
                    warnings.append(f"OpenSky failed, using the recorded sample: {exc}")
            elif source == "opensky":
                raise OpenSkyError("No OpenSky credentials: put credentials.json in the project root")
        if raw is None:
            raw, used = JsonFile(self.sample_path).read(), "sample"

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
    args = parser.parse_args()
    result = Container(Settings.from_env()).flight_updater.update(args.source)
    print(f"Source: {result['source']} | flights: {result['flights']} "
          f"(departures {result['departures']}) | saved at {result['generated_at']}")
    for warning in result["warnings"]:
        print("[!]", warning)


if __name__ == "__main__":
    main()
