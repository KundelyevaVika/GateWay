"""Keeps data/flights.json fresh.

Run by hand:   python -m gateway.ingest.updater [--source auto|opensky|sample]
The server also calls FlightUpdater.ensure_fresh() on start-up.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from gateway.ingest.converter import HOME_ICAO, FlightConverter
from gateway.ingest.opensky import OpenSkyClient, OpenSkyError
from gateway.repositories import FlightRepository, JsonFile


class FlightUpdater:
    def __init__(self, repo: FlightRepository, converter: FlightConverter, client: OpenSkyClient,
                 sample_path: Path, clock: Callable[[], datetime]):
        self.repo, self.converter, self.client = repo, converter, client
        self.sample_path, self.clock = sample_path, clock

    def is_fresh(self) -> bool:
        generated = self.repo.load_document().get("generated_at")
        return bool(generated) and datetime.fromisoformat(generated).date() == self.clock().date()

    def ensure_fresh(self) -> dict[str, Any] | None:
        return None if self.is_fresh() else self.update("auto")

    def update(self, source: str = "auto") -> dict[str, Any]:
        """source: 'opensky' (needs credentials), 'sample' (recorded day, works offline) or 'auto'."""
        warnings: list[str] = []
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
        self.repo.save_document(document)
        flights = document["flights"]
        return {"source": used, "flights": len(flights),
                "departures": sum(f["type"] == "departure" for f in flights),
                "generated_at": document["generated_at"], "warnings": warnings}


def main() -> None:
    from gateway.api.container import Container
    from gateway.config import Settings

    parser = argparse.ArgumentParser(description="Refresh data/flights.json")
    parser.add_argument("--source", choices=["auto", "opensky", "sample"], default="auto")
    args = parser.parse_args()
    result = Container(Settings.from_env()).flight_updater.update(args.source)
    print(f"Source: {result['source']} | flights: {result['flights']} "
          f"(departures {result['departures']}) | saved at {result['generated_at']}")
    for warning in result["warnings"]:
        print("[!]", warning)


if __name__ == "__main__":
    main()
