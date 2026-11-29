"""Official departures board of Bratislava Airport (bts.aero), used as the live source
of gates and statuses when GATEWAY_BTS_BOARD=1.

The page is the airport's public "vertical boarding display":
    FLIGHT (with the airline as the logo's alt text) | TO (with "GATE nn") | SCH (time + status) | EST
No terms of use explicitly allowing or forbidding reuse were found (checked 2026-11-28), so:
* it is OFF by default and meant for the hackathon demo only;
* the server asks at most once every few minutes;
* a failed request is retried once with browser-like headers (the site is behind Cloudflare);
* if the page still cannot be read, the client replays the last good snapshot, so the board
  keeps its real gates for a few more minutes; without any snapshot the app falls back
  to the recorded OpenSky sample.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser

import httpx

BOARD_URL = "https://www.bts.aero/en/services/vertical-boarding-display/departures/"
USER_AGENT = "Gateway hackathon prototype (passenger assistant demo)"

FLIGHT_RE = re.compile(r"^([A-Z0-9]{2})\s?(\d{1,4}[A-Z]?)\b\s*(.*)$")
GATE_RE = re.compile(r"\bGATE\s*0*(\d{1,2})\b", re.I)
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


class BtsBoardError(RuntimeError):
    pass


@dataclass
class BoardRow:
    flight_id: str          # IATA flight number as shown, e.g. "FR5889"
    airline: str
    destination: str        # as shown, e.g. "ROME-CIAMPINO"
    gate: int | None
    scheduled: str          # "HH:MM"
    expected: str | None    # "HH:MM"
    raw_status: str         # e.g. "BOARDING", "DELAYED", "DEP 11.8. 19:42", ""


class _TableCells(HTMLParser):
    """Collects the text of every table row as a list of cell strings, plus the alt text
    of images inside each row (the airline name on the real board is the logo's alt)."""

    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self.alts: list[list[str]] = []          # one list of alt texts per collected row
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._alts: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
            self._alts = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")
        elif tag == "img" and self._alts is not None:
            alt = dict(attrs).get("alt", "").strip()
            if alt:
                self._alts.append(alt)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
                self.alts.append(self._alts or [])
            self._row, self._alts = None, None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


class BoardParser:
    @staticmethod
    def parse(html: str) -> list[BoardRow]:
        collector = _TableCells()
        collector.feed(html)
        rows = []
        for i, cells in enumerate(collector.rows):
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
                # The airline name is not in the cell text on the live page — it is the alt
                # of the logo image; the text (when present, e.g. in tests/older layouts) wins.
                airline=flight.group(3).strip() or " ".join(collector.alts[i]).strip(),
                destination=destination, gate=int(gate.group(1)) if gate else None,
                scheduled=scheduled.group(0).zfill(5), expected=expected.group(0).zfill(5) if expected else None,
                raw_status=status,
            ))
        return rows


def map_status(raw: str) -> str | None:
    """Board wording -> our status. None = no live status, derive it from the clock."""
    text = raw.upper()
    if not text:
        return None
    if text.startswith("DEP") or "DEPARTED" in text:
        return "departed"
    if "CANCEL" in text or "ZRUŠ" in text:
        return "cancelled"
    if "BOARDING" in text:
        return "boarding"
    if "CLOSED" in text or "FINAL" in text:
        return "gate_closed"
    if "DELAY" in text:
        return "delayed"
    if "OPEN" in text or "CHECK" in text:
        return "on_time"   # check-in open
    return None


class BtsBoardClient:
    def __init__(self, url: str = BOARD_URL, timeout_s: float = 10.0, http: httpx.Client | None = None):
        self.url, self.timeout_s, self._http = url, timeout_s, http

    def fetch(self) -> list[BoardRow]:
        try:
            client = self._http or httpx.Client(timeout=self.timeout_s, headers={"User-Agent": USER_AGENT})
            response = client.get(self.url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise BtsBoardError(f"Cannot load the airport board: {exc}") from None
        rows = BoardParser.parse(response.text)
        if not rows:
            raise BtsBoardError("The airport board page has no recognisable flight rows (layout changed?)")
        return rows
