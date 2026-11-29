"""Official departures & arrivals board of Bratislava Airport (bts.aero), used as the live source
of flights, carriers, gates and statuses when GATEWAY_BTS_BOARD=1 (default on server start).

Combines:
1. Main live schedule at https://www.bts.aero/en/ (today's Departures + Arrivals, carriers, statuses)
2. Vertical boarding display at https://www.bts.aero/en/services/vertical-boarding-display/departures/
   (live Gate numbers for today's departures).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser

import httpx

BOARD_URL = "https://www.bts.aero/en/services/vertical-boarding-display/departures/"
HOME_BOARD_URL = "https://www.bts.aero/en/"
USER_AGENT = "Gateway hackathon prototype (passenger assistant demo)"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

FLIGHT_RE = re.compile(r"^([A-Z0-9]{2})\s?(\d{1,4}[A-Z]?)\b\s*(.*)$")
DATE_ROW_RE = re.compile(r"^\d{1,2}\.\s*\d{1,2}\.\s*\d{4}$")
GATE_RE = re.compile(r"\bGATE\s*0*(\d{1,2})\b", re.I)
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


class BtsBoardError(RuntimeError):
    pass


@dataclass
class BoardRow:
    flight_id: str          # IATA flight number as shown, e.g. "FR5719"
    airline: str
    destination: str        # destination (for departure) or origin (for arrival), e.g. "ZANZIBAR"
    gate: int | None
    scheduled: str          # "HH:MM"
    expected: str | None    # "HH:MM"
    raw_status: str         # e.g. "BOARDING", "LANDED", "DELAYED", "DEP 11.8. 19:42", ""
    kind: str = "departure" # "departure" | "arrival"


class _TableCells(HTMLParser):
    """Collects the text of every table row as a list of cell strings."""

    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


class BoardParser:
    @staticmethod
    def parse(html: str, today_only: bool = False) -> list[BoardRow]:
        """Parses the vertical boarding display: FLIGHT | TO (with GATE nn) | SCH | EST."""
        collector = _TableCells()
        collector.feed(html)
        rows: list[BoardRow] = []
        for cells in collector.rows:
            if len(cells) == 1 and DATE_ROW_RE.match(cells[0].strip()):
                if today_only and rows:
                    break
                continue
            if len(cells) < 3:
                continue
            flight = FLIGHT_RE.match(cells[0])
            scheduled = TIME_RE.search(cells[2])
            if not flight or not scheduled:
                continue  # header row or something else
            gate = GATE_RE.search(cells[1])
            destination = (cells[1][:gate.start()] if gate else cells[1]).strip()
            status = cells[2][scheduled.end():].strip()
            expected = TIME_RE.search(cells[3]) if len(cells) > 3 else None
            rows.append(BoardRow(
                flight_id=flight.group(1) + flight.group(2),
                airline=flight.group(3).strip(),
                destination=destination,
                gate=int(gate.group(1)) if gate else None,
                scheduled=scheduled.group(0).zfill(5),
                expected=expected.group(0).zfill(5) if expected else None,
                raw_status=status,
                kind="departure",
            ))
        return rows

    @staticmethod
    def parse_home_tables(html: str, gates_lookup: dict[tuple[str, str], int | None] | None = None) -> list[BoardRow]:
        """Parses both Departures and Arrivals tables from https://www.bts.aero/en/ for today."""
        collector = _TableCells()
        collector.feed(html)
        gates = gates_lookup or {}

        sections: list[list[list[str]]] = []
        current_section: list[list[str]] | None = None
        for cells in collector.rows:
            if len(cells) >= 6 and cells[1] == "Time" and cells[3] == "Airline":
                current_section = []
                sections.append(current_section)
                continue
            if current_section is not None:
                current_section.append(cells)

        results: list[BoardRow] = []
        for idx, section_rows in enumerate(sections[:2]):
            kind = "departure" if idx == 0 else "arrival"
            for cells in section_rows:
                if len(cells) == 1 and DATE_ROW_RE.match(cells[0].strip()):
                    # Stop at tomorrow's date separator so the board reflects today's exact schedule
                    break
                if len(cells) < 7:
                    continue
                sched_match = TIME_RE.search(cells[1])
                city = cells[2].strip()
                airline_cell = cells[3].strip()
                carrier_cell = cells[4].strip()
                exp_match = TIME_RE.search(cells[5])
                raw_status = cells[6].strip()

                flight_match = FLIGHT_RE.match(airline_cell)
                if not sched_match or not flight_match or not city:
                    continue

                flight_id = flight_match.group(1) + flight_match.group(2)
                trailing_airline = flight_match.group(3).lstrip("- ").strip()
                airline = carrier_cell or trailing_airline
                sched_str = sched_match.group(0).zfill(5)
                exp_str = exp_match.group(0).zfill(5) if exp_match else None
                gate = gates.get((flight_id, sched_str)) if kind == "departure" else None

                results.append(BoardRow(
                    flight_id=flight_id,
                    airline=airline,
                    destination=city,
                    gate=gate,
                    scheduled=sched_str,
                    expected=exp_str,
                    raw_status=raw_status,
                    kind=kind,
                ))
        return results


def map_status(raw: str) -> str | None:
    """Board wording -> our status. None = no live status, derive it from the clock."""
    text = raw.upper()
    if not text:
        return None
    if "LANDED" in text or "PRIST" in text or "ARRIVED" in text:
        return "landed"
    if text.startswith("DEP") or "DEPARTED" in text or "ODLET" in text:
        return "departed"
    if "CANCEL" in text or "ZRUŠ" in text:
        return "cancelled"
    if "BOARDING" in text:
        return "boarding"
    if "CLOSED" in text or "FINAL" in text:
        return "gate_closed"
    if "DELAY" in text or "MEŠK" in text:
        return "delayed"
    if "APPROACH" in text:
        return "approaching"
    if "OPEN" in text or "CHECK" in text:
        return "on_time"   # check-in open
    return None


class BtsBoardClient:
    def __init__(self, url: str = BOARD_URL, timeout_s: float = 10.0, http: httpx.Client | None = None):
        self.url, self.timeout_s, self._http = url, timeout_s, http

    def fetch(self) -> list[BoardRow]:
        # Custom injected HTTP client (used in offline unit tests)
        if self._http is not None:
            try:
                response = self._http.get(self.url)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise BtsBoardError(f"Cannot load the airport board: {exc}") from None
            rows = BoardParser.parse(response.text)
            if not rows:
                raise BtsBoardError("The airport board page has no recognisable flight rows (layout changed?)")
            return rows

        # Live fetch: combine vertical display (gates) + home schedule (departures & arrivals + carriers)
        gates_lookup: dict[tuple[str, str], int | None] = {}
        vertical_rows: list[BoardRow] = []
        try:
            with httpx.Client(
                timeout=self.timeout_s,
                follow_redirects=True,
                headers={"User-Agent": USER_AGENT},
            ) as v_client:
                v_resp = v_client.get(self.url)
                v_resp.raise_for_status()
                vertical_rows = BoardParser.parse(v_resp.text, today_only=True)
                for r in vertical_rows:
                    if r.gate is not None:
                        gates_lookup[(r.flight_id, r.scheduled)] = r.gate
        except httpx.HTTPError as exc:
            vertical_err = exc
        else:
            vertical_err = None

        try:
            with httpx.Client(
                timeout=self.timeout_s,
                follow_redirects=True,
                headers={"User-Agent": BROWSER_USER_AGENT},
            ) as h_client:
                h_resp = h_client.get(HOME_BOARD_URL)
                h_resp.raise_for_status()
                home_rows = BoardParser.parse_home_tables(h_resp.text, gates_lookup=gates_lookup)
                if home_rows:
                    return home_rows
        except httpx.HTTPError:
            pass

        if vertical_rows:
            return vertical_rows
        if vertical_err is not None:
            raise BtsBoardError(f"Cannot load the airport board: {vertical_err}") from None
        raise BtsBoardError("The airport board page has no recognisable flight rows (layout changed?)")
