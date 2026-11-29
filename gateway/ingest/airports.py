"""Which airport the flight board is for. Switch with GATEWAY_AIRPORT or ?airport=<ICAO|IATA>.

A profile says where to download flights (ICAO code for OpenSky), the local time zone,
coordinates, and which real gates exist, split by Schengen / non-Schengen, so simulated gate
assignments always use gates that exist at that airport.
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
    lat: float = 0.0
    lon: float = 0.0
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
    timezone="Europe/Bratislava", lat=48.1702, lon=17.2127,
    gates_from_map=True, belts_from_map=True, has_bts_board=True,
)

COPENHAGEN = AirportProfile(
    icao="EKCH", iata="CPH", city="Copenhagen", name="Copenhagen Airport, Kastrup",
    timezone="Europe/Copenhagen", lat=55.6180, lon=12.6508,
    gates_schengen=(_seq("A", range(4, 35, 2)) + _seq("B", (4, 5, 6, 7, 8, 9, 10, 15, 16, 19))
                    + _seq("D", (1, 2, 3, 4, 101, 102, 103, 104))),
    gates_non_schengen=_seq("C", (27, 28, 29, 30, 32, 33, 34, 35, 36, 37, 39)) + _seq("E", range(70, 79)),
)

VIENNA = AirportProfile(
    icao="LOWW", iata="VIE", city="Vienna", name="Vienna International Airport",
    timezone="Europe/Vienna", lat=48.1103, lon=16.5697,
    gates_schengen=_seq("F", range(1, 25, 2)) + _seq("C", range(31, 42)),
    gates_non_schengen=_seq("G", range(1, 19, 2)) + _seq("D", range(21, 29)),
)

ATHENS = AirportProfile(
    icao="LGAV", iata="ATH", city="Athens", name="Athens International Airport",
    timezone="Europe/Athens", lat=37.9364, lon=23.9445,
    gates_schengen=_seq("B", range(1, 28, 2)),
    gates_non_schengen=_seq("A", range(1, 22, 2)),
)

PRAGUE = AirportProfile(
    icao="LKPR", iata="PRG", city="Prague", name="Václav Havel Airport Prague",
    timezone="Europe/Prague", lat=50.1008, lon=14.2600,
    gates_schengen=_seq("C", range(1, 22, 2)) + _seq("D", range(1, 7)),
    gates_non_schengen=_seq("A", range(1, 9)) + _seq("B", range(1, 15, 2)),
)

LONDON_STANSTED = AirportProfile(
    icao="EGSS", iata="STN", city="London Stansted", name="London Stansted Airport",
    timezone="Europe/London", lat=51.8850, lon=0.2350,
    gates_schengen=_seq("", (1, 3, 5, 7, 9, 11, 14, 16, 22, 25, 31, 42, 46, 51, 82, 85)),
    gates_non_schengen=_seq("", (2, 4, 6, 8, 12, 15, 18, 24, 28, 33, 44, 48, 53, 81, 84, 88)),
)

BARCELONA = AirportProfile(
    icao="LEBL", iata="BCN", city="Barcelona", name="Josep Tarradellas Barcelona–El Prat",
    timezone="Europe/Madrid", lat=41.2974, lon=2.0833,
    gates_schengen=_seq("A", range(1, 21, 2)) + _seq("B", range(21, 43, 3)) + _seq("C", range(51, 65, 3)),
    gates_non_schengen=_seq("D", range(1, 19, 2)) + _seq("E", range(70, 84, 2)),
)

PROFILES: dict[str, AirportProfile] = {
    p.icao: p for p in (BRATISLAVA, COPENHAGEN, VIENNA, ATHENS, PRAGUE, LONDON_STANSTED, BARCELONA)
}
DEFAULT_AIRPORT = "EKCH"


def list_profiles() -> list[AirportProfile]:
    return list(PROFILES.values())


def get_profile(code: str) -> AirportProfile:
    code = code.strip().upper()
    for profile in PROFILES.values():
        if code in (profile.icao, profile.iata):
            return profile
    raise ValueError(f"Unknown airport '{code}'. Known: {', '.join(PROFILES)}")
