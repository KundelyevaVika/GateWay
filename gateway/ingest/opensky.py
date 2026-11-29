"""OpenSky Network client: raw arrivals/departures for one airport and time interval."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

FLIGHT_FIELDS = (
    "icao24", "callsign", "firstSeen", "lastSeen", "estDepartureAirport", "estArrivalAirport",
)


class OpenSkyError(RuntimeError):
    pass


class OpenSkyClient:
    """Thin wrapper around the official `opensky_api` package (imported lazily,
    so the rest of the app works without it)."""

    def __init__(self, credentials_path: Path | None = None):
        self.credentials_path = credentials_path

    @property
    def has_credentials(self) -> bool:
        env = os.getenv("OPENSKY_CLIENT_ID") and os.getenv("OPENSKY_CLIENT_SECRET")
        return bool(env) or bool(self.credentials_path and self.credentials_path.is_file())

    def _api(self):
        try:
            from opensky_api import OpenSkyApi, TokenManager
        except ImportError as exc:  # pragma: no cover - depends on optional package
            raise OpenSkyError("Package opensky_api is not installed (see requirements.txt)") from exc
        cid, secret = os.getenv("OPENSKY_CLIENT_ID"), os.getenv("OPENSKY_CLIENT_SECRET")
        if cid and secret:
            return OpenSkyApi(client_id=cid, client_secret=secret)
        if self.credentials_path and self.credentials_path.is_file():
            return OpenSkyApi(token_manager=TokenManager.from_json_file(str(self.credentials_path)))
        raise OpenSkyError("No OpenSky credentials: put credentials.json in the project root")

    @staticmethod
    def yesterday_utc() -> tuple[int, int]:
        day = (datetime.now(timezone.utc) - timedelta(days=1)).date()
        start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        return int(start.timestamp()), int((start + timedelta(days=1)).timestamp()) - 1

    @staticmethod
    def _to_dict(flight: Any) -> dict[str, Any]:
        data = {name: getattr(flight, name, None) for name in FLIGHT_FIELDS}
        if isinstance(data["callsign"], str):
            data["callsign"] = data["callsign"].strip()
        return data

    def fetch(self, airport: str, begin: int, end: int) -> dict[str, Any]:
        """OpenSky allows at most one day per request, so the interval is split by UTC day.

        Every failure (wrong credentials, network, rate limit) becomes OpenSkyError, so the
        updater can fall back to the recorded sample instead of failing the refresh."""
        try:
            return self._fetch(airport, begin, end)
        except OpenSkyError:
            raise
        except Exception as exc:  # noqa: BLE001 - opensky_api raises requests/HTTP errors of all kinds
            text = str(exc)
            if "401" in text or "Unauthorized" in text:
                raise OpenSkyError("OpenSky rejected the credentials (401): check client_id and "
                                   "client_secret in credentials.json") from exc
            raise OpenSkyError(f"OpenSky request failed: {text}") from exc

    def _fetch(self, airport: str, begin: int, end: int) -> dict[str, Any]:
        arrivals, departures = [], []
        api = self._api()
        with api:
            cursor = begin
            while cursor < end:
                day_end = min(end, (cursor // 86400 + 1) * 86400 - 1)
                got_arr = api.get_arrivals_by_airport(airport, cursor, day_end)
                got_dep = api.get_departures_by_airport(airport, cursor, day_end)
                if got_arr is None or got_dep is None:
                    raise OpenSkyError(f"OpenSky returned no data for {airport} {cursor}..{day_end}")
                arrivals += [self._to_dict(f) for f in got_arr]
                departures += [self._to_dict(f) for f in got_dep]
                cursor = day_end + 1
        return {"airport": {"icao": airport}, "query": {"begin": begin, "end": end},
                "arrivals": arrivals, "departures": departures}
