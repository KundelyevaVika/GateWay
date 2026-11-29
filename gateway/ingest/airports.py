"""Which airport the flight board is for. Switch with GATEWAY_AIRPORT=LZIB | EKCH.

A profile says where to download flights (ICAO code for OpenSky), the local time zone,
and which real gates exist, split by Schengen / non-Schengen, so simulated gate
assignments always use gates that exist at that airport.

Bratislava (LZIB / BTS) is the default and the only airport whose map is digitised (data/):
* gates 1-8 are Schengen (floor 3), gates 9-13 non-Schengen (floor 2) — bts-terminal-map-2018
  (data/places.json), confirmed against the live bts.aero departures board on 2026-11-28
  (gates 02, 04, 07, 11, 13 were shown); 
* LZIB has the airport's official departures board (bts.aero), the source of real gates
  and statuses when GATEWAY_BTS_BOARD=1 (see ingest/bts_board.py).

Copenhagen (EKCH / CPH) is the old demo airport (set GATEWAY_AIRPORT=EKCH):
* piers A, B and D serve Schengen flights; piers C and E non-Schengen (passport control on the
  way to C and E); pier F low-cost (not used here: its gate numbers were not confirmed);
* gate numbers from public gate lists (flightqueue.com CPH terminal map) and the EKCH aerodrome
  chart in the Danish AIP (E70-E78).
A gate is linked to the terminal map (gate_place_id) only if data/places.json has a place named
"Gate <label>" or "<label>"; until the map team adds Copenhagen, routes to CPH gates are unavailable.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AirportProfile:
    icao: str
    iata: str
    city: str
    name: str
    timezone: str
    gates_schengen: tuple[str, ...] = ()
    gates_non_schengen: tuple[str, ...] = ()
    gates_from_map: bool = False        # take gates from data/places.json instead of the lists above
    belts_from_map: bool = False
    has_bts_board: bool = False         # official bts.aero board exists (Bratislava only)

    @property
    def sample_name(self) -> str:
        return f"{self.icao}.json"


def _seq(prefix: str, numbers) -> tuple[str, ...]:
    return tuple(f"{prefix}{n}" for n in numbers)


BRATISLAVA = AirportProfile(
    icao="LZIB", iata="BTS", city="Bratislava", name="M. R. Štefánik Airport, Bratislava",
    timezone="Europe/Bratislava", gates_from_map=True, belts_from_map=True, has_bts_board=True,
)

COPENHAGEN = AirportProfile(
    icao="EKCH", iata="CPH", city="Copenhagen", name="Copenhagen Airport, Kastrup",
    timezone="Europe/Copenhagen",
    gates_schengen=(_seq("A", range(4, 35, 2)) + _seq("B", (4, 5, 6, 7, 8, 9, 10, 15, 16, 19))
                    + _seq("D", (1, 2, 3, 4, 101, 102, 103, 104))),
    gates_non_schengen=_seq("C", (27, 28, 29, 30, 32, 33, 34, 35, 36, 37, 39)) + _seq("E", range(70, 79)),
)

PROFILES: dict[str, AirportProfile] = {p.icao: p for p in (BRATISLAVA, COPENHAGEN)}
DEFAULT_AIRPORT = "LZIB"


def get_profile(code: str) -> AirportProfile:
    code = code.strip().upper()
    for profile in PROFILES.values():
        if code in (profile.icao, profile.iata):
            return profile
    raise ValueError(f"Unknown airport '{code}'. Known: {', '.join(PROFILES)}")
