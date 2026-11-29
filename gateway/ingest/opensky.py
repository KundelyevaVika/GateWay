"""OpenSky Network OAuth2 REST client: raw arrivals, departures, and live ADS-B states."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

TOKEN_URL = "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"
API_BASE = "https://opensky-network.org/api"

FLIGHT_FIELDS = (
    "icao24", "callsign", "firstSeen", "lastSeen", "estDepartureAirport", "estArrivalAirport",
)


class OpenSkyError(RuntimeError):
    pass


class OpenSkyClient:
    """Native httpx OAuth2 client for OpenSky Network (client_credentials flow with token caching)."""

    def __init__(self, credentials_path: Path | None = None, timeout_s: float = 22.0):
        self.credentials_path = credentials_path
        self.timeout_s = timeout_s
        self._cached_token: str | None = None
        self._token_expires_at: float = 0.0

    def _read_credentials(self) -> tuple[str, str] | None:
        cid = os.getenv("OPENSKY_CLIENT_ID")
        secret = os.getenv("OPENSKY_CLIENT_SECRET")
        if cid and secret:
            return cid.strip(), secret.strip()
        if self.credentials_path and self.credentials_path.is_file():
            try:
                raw = json.loads(self.credentials_path.read_text(encoding="utf-8"))
                file_cid = (raw.get("clientId") or raw.get("client_id") or "").strip()
                file_sec = (raw.get("clientSecret") or raw.get("client_secret") or "").strip()
                if file_cid and file_sec:
                    return file_cid, file_sec
            except Exception as exc:
                raise OpenSkyError(f"Invalid credentials JSON in {self.credentials_path}: {exc}") from exc
        return None

    @property
    def has_credentials(self) -> bool:
        return self._read_credentials() is not None

    def _get_bearer_token(self, http: httpx.Client) -> str:
        now = time.monotonic()
        if self._cached_token and now < self._token_expires_at - 45:
            return self._cached_token

        creds = self._read_credentials()
        if not creds:
            raise OpenSkyError("No OpenSky credentials: put credentials.json in the project root")

        client_id, client_secret = creds
        try:
            resp = http.post(
                TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
            )
        except httpx.HTTPError as exc:
            raise OpenSkyError(f"OpenSky OAuth2 connection error: {exc}") from exc

        if resp.status_code != 200:
            raise OpenSkyError(f"OpenSky OAuth2 token failed (HTTP {resp.status_code}): {resp.text[:200]}")

        payload = resp.json()
        token = payload.get("access_token")
        if not token:
            raise OpenSkyError("OpenSky OAuth2 response did not contain access_token")

        expires_in = int(payload.get("expires_in") or 1800)
        self._cached_token = token
        self._token_expires_at = now + expires_in
        return token

    @staticmethod
    def yesterday_utc() -> tuple[int, int]:
        day = (datetime.now(timezone.utc) - timedelta(days=1)).date()
        start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        return int(start.timestamp()), int((start + timedelta(days=1)).timestamp()) - 1

    @staticmethod
    def _clean_movement(item: dict[str, Any]) -> dict[str, Any]:
        data = {name: item.get(name) for name in FLIGHT_FIELDS}
        if isinstance(data.get("callsign"), str):
            data["callsign"] = data["callsign"].strip()
        return data

    def _fetch_endpoint(self, http: httpx.Client, endpoint: str, airport: str,
                        begin: int, end: int, headers: dict[str, str]) -> list[dict[str, Any]]:
        try:
            resp = http.get(
                f"{API_BASE}/flights/{endpoint}",
                params={"airport": airport, "begin": begin, "end": end},
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise OpenSkyError(f"OpenSky {endpoint} request failed for {airport}: {exc}") from exc

        # OpenSky returns 404 when zero flights match the interval
        if resp.status_code == 404:
            return []
        if resp.status_code != 200:
            raise OpenSkyError(f"OpenSky {endpoint} HTTP {resp.status_code} for {airport}: {resp.text[:180]}")

        raw_list = resp.json()
        if not isinstance(raw_list, list):
            return []
        return [self._clean_movement(row) for row in raw_list if isinstance(row, dict)]

    def fetch(self, airport: str, begin: int, end: int) -> dict[str, Any]:
        """OpenSky allows at most one day per request, so the interval is split by UTC day."""
        arrivals: list[dict[str, Any]] = []
        departures: list[dict[str, Any]] = []
        airport_upper = airport.strip().upper()

        with httpx.Client(timeout=self.timeout_s) as http:
            token = self._get_bearer_token(http)
            headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
            cursor = begin
            while cursor < end:
                day_end = min(end, (cursor // 86400 + 1) * 86400 - 1)
                arrivals += self._fetch_endpoint(http, "arrival", airport_upper, cursor, day_end, headers)
                departures += self._fetch_endpoint(http, "departure", airport_upper, cursor, day_end, headers)
                cursor = day_end + 1

        return {
            "airport": {"icao": airport_upper},
            "query": {"begin": begin, "end": end},
            "arrivals": arrivals,
            "departures": departures,
        }

    def fetch_live_state(self, icao24: str) -> dict[str, Any] | None:
        """Fetch live ADS-B transponder state vector from OpenSky /states/all for a single aircraft."""
        clean_hex = icao24.strip().lower()
        if not clean_hex:
            return None
        with httpx.Client(timeout=10.0) as http:
            token = self._get_bearer_token(http)
            headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
            try:
                resp = http.get(f"{API_BASE}/states/all", params={"icao24": clean_hex}, headers=headers)
            except httpx.HTTPError as exc:
                raise OpenSkyError(f"OpenSky states request failed: {exc}") from exc

            if resp.status_code != 200:
                return None
            body = resp.json()
            states = body.get("states") or []
            if not states:
                return None
            s = states[0]
            # OpenSky state vector indices: 0=icao24, 1=callsign, 5=lon, 6=lat, 7=baro_alt(m), 8=on_ground, 9=vel(m/s), 10=true_track
            if s[5] is None or s[6] is None:
                return None
            return {
                "icao24": s[0],
                "callsign": (s[1] or "").strip(),
                "longitude": float(s[5]),
                "latitude": float(s[6]),
                "baro_altitude_m": float(s[7]) if s[7] is not None else None,
                "on_ground": bool(s[8]),
                "velocity_kmh": round(float(s[9]) * 3.6) if s[9] is not None else None,
                "true_track_deg": float(s[10]) if s[10] is not None else None,
                "updated_at": body.get("time"),
            }
