"""Airline departure-deadline rules (data/avia_rules.json) turned into reminders.

The file is a reviewed snapshot of published airline rules, not a live flight feed, and it
carries its own interpretation rules. They are enforced here:

* ``deadline_at = scheduled_departure - minutes_before_scheduled_departure``; a delayed flight
  does not move an airline deadline.
* Only ``value_status == exact_published_offset`` may drive a countdown. ``approximate_only``,
  ``range_only``, ``conflicting``, ``service_unavailable`` and ``unknown_exact_value`` never do.
* ``automation_eligible: false`` means the rule may be quoted but must not become a timed
  reminder, so it is reported as unresolved instead.
* A scope attribute we cannot resolve (cabin, passenger status, flight duration...) makes the
  rule *unknown*, never true.
* A more specific rule (airport / route / status) wins over the general default.
* After the file's ``review_due_on`` the exact countdowns are switched off.
* A ``gate_arrival_deadline`` is "be at the gate by", not a physical closure; the reminder text
  and the prompt keep that wording.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable

from gateway.config import PROJECT_ROOT
from gateway.models import Flight
from gateway.repositories import JsonFile

if TYPE_CHECKING:  # pragma: no cover - typing only
    from gateway.services.places import PlaceService

RULES_FILE = PROJECT_ROOT / "data" / "avia_rules.json"

EVENTS = ("online_checkin_closes", "airport_checkin_closes", "checkin_arrival_deadline",
          "bag_drop_closes", "gate_arrival_deadline", "boarding_closes", "gate_closes",
          "airport_arrival_recommended")

# event -> (kind, where the passenger has to go)
EVENT_KIND: dict[str, tuple[str, str]] = {
    "online_checkin_closes": ("deadline", "online"),
    "airport_checkin_closes": ("deadline", "counter"),
    "checkin_arrival_deadline": ("deadline", "counter"),
    "bag_drop_closes": ("deadline", "counter"),
    "gate_arrival_deadline": ("deadline", "gate"),
    "boarding_closes": ("deadline", "gate"),
    "gate_closes": ("deadline", "gate"),
    "airport_arrival_recommended": ("recommendation", "airport"),
}
EVENT_LABEL: dict[str, dict[str, str]] = {
    "online_checkin_closes": {"ru": "Окончание онлайн-регистрации", "en": "Online check-in closes",
                              "sk": "Koniec online odbavenia"},
    "airport_checkin_closes": {"ru": "Регистрация на стойке закрывается", "en": "Airport check-in closes",
                               "sk": "Odbavenie na pulte sa zatvára"},
    "checkin_arrival_deadline": {"ru": "Явиться к стойке", "en": "Report at the counter",
                                 "sk": "Dostaviť sa k pultu"},
    "bag_drop_closes": {"ru": "Приём багажа закрывается", "en": "Bag drop closes",
                        "sk": "Príjem batožiny sa zatvára"},
    "gate_arrival_deadline": {"ru": "Быть у гейта", "en": "Be at the gate",
                              "sk": "Byť pri bráne"},
    "boarding_closes": {"ru": "Посадка заканчивается", "en": "Boarding closes",
                        "sk": "Nástup sa končí"},
    "gate_closes": {"ru": "Гейт закрывается", "en": "Gate closes", "sk": "Brána sa zatvára"},
    "airport_arrival_recommended": {"ru": "Быть в аэропорту", "en": "Be at the airport",
                                    "sk": "Byť na letisku"},
    "boarding_opens": {"ru": "Посадка открывается", "en": "Boarding opens", "sk": "Nástup sa začína"},
}
# {airline}, {at}, {offset} are filled in; {where} carries the "where to go" sentence.
EVENT_TEXT: dict[str, dict[str, str]] = {
    "online_checkin_closes": {
        "ru": "Онлайн-регистрация закрывается в {at} — за {offset} мин до вылета (правило {airline}).",
        "en": "Online check-in closes at {at}, {offset} min before departure ({airline} policy).",
        "sk": "Online odbavenie sa zatvára o {at}, {offset} min pred odletom (pravidlo {airline})."},
    "airport_checkin_closes": {
        "ru": "Регистрация на стойке закрывается в {at} — за {offset} мин до вылета (правило {airline}).",
        "en": "Airport check-in closes at {at}, {offset} min before departure ({airline} policy).",
        "sk": "Odbavenie na pulte sa zatvára o {at}, {offset} min pred odletom (pravidlo {airline})."},
    "checkin_arrival_deadline": {
        "ru": "К стойке регистрации нужно явиться не позже {at} — за {offset} мин до вылета (правило {airline}).",
        "en": "Report at the check-in counter by {at}, {offset} min before departure ({airline} policy).",
        "sk": "K pultu sa treba dostaviť najneskôr o {at}, {offset} min pred odletom (pravidlo {airline})."},
    "bag_drop_closes": {
        "ru": "Приём сдаваемого багажа закрывается в {at} — за {offset} мин до вылета (правило {airline}).",
        "en": "Bag drop closes at {at}, {offset} min before departure ({airline} policy).",
        "sk": "Príjem batožiny sa zatvára o {at}, {offset} min pred odletom (pravidlo {airline})."},
    "gate_arrival_deadline": {
        "ru": "Будьте у гейта готовы к посадке к {at} — за {offset} мин до вылета (правило {airline}).",
        "en": "Be at the gate ready to board by {at}, {offset} min before departure ({airline} policy).",
        "sk": "Buďte pri bráne pripravení na nástup o {at}, {offset} min pred odletom (pravidlo {airline})."},
    "boarding_closes": {
        "ru": "Посадка заканчивается в {at} — за {offset} мин до вылета (правило {airline}).",
        "en": "Boarding closes at {at}, {offset} min before departure ({airline} policy).",
        "sk": "Nástup sa končí o {at}, {offset} min pred odletom (pravidlo {airline})."},
    "gate_closes": {
        "ru": "По правилу {airline} гейт закрывается в {at} — за {offset} мин до вылета.",
        "en": "{airline} closes the gate at {at}, {offset} min before departure.",
        "sk": "Podľa pravidla {airline} sa brána zatvára o {at}, {offset} min pred odletom."},
    "airport_arrival_recommended": {
        "ru": "Авиакомпания {airline} рекомендует быть в аэропорту в {at} — за {offset} мин до вылета.",
        "en": "{airline} recommends being at the airport by {at}, {offset} min before departure.",
        "sk": "Spoločnosť {airline} odporúča byť na letisku o {at}, {offset} min pred odletom."},
    "boarding_opens": {
        "ru": "Посадка открывается примерно в {at} (оценка по расписанию, не по правилам авиакомпании).",
        "en": "Boarding opens around {at} (estimate from the schedule, not an airline rule).",
        "sk": "Nástup sa začína približne o {at} (odhad z letového poriadku, nie pravidlo spoločnosti)."},
}
WHERE_TEXT: dict[str, dict[str, str]] = {
    "online": {"ru": "Сделать это можно на сайте или в приложении авиакомпании.",
               "en": "You can do this on the airline's website or app.",
               "sk": "Urobíte to na webe alebo v aplikácii spoločnosti."},
    "counter": {"ru": "Стойки регистрации и приёма багажа — 1 этаж.",
                "en": "Check-in and bag-drop counters are on floor 1.",
                "sk": "Prepravné pulty a príjem batožiny sú na 1. poschodí."},
    "gate": {"ru": "Выход {gate}{floor}.", "en": "Gate {gate}{floor}.",
             "sk": "Brána {gate}{floor}."},
    "airport": {"ru": "Вход в терминал — 1 этаж, затем досмотр.",
                "en": "The terminal entrance is on floor 1, security is next.",
                "sk": "Vstup do terminálu je na 1. poschodí, nasleduje kontrola."},
}
FLOOR_TEXT = {"ru": ", этаж {n}", "en": " on floor {n}", "sk": ", poschodie {n}"}
CONFIDENCE_TEXT = {
    "ru": " Источник — официальная страница авиакомпании.",
    "en": " Source: the airline's official page.",
    "sk": " Zdroj: oficiálna stránka spoločnosti.",
}
RECHECK_TEXT = {
    "ru": " Правило взято из официальной выдержки: уточните срок на стойке или у авиакомпании.",
    "en": " This rule comes from an official search excerpt: confirm the time with the airline.",
    "sk": " Pravidlo je z oficiálneho výňatku: potvrďte čas u spoločnosti.",
}
STALE_TEXT = {
    "ru": " Справочник правил требует повторной проверки, поэтому точный отсчёт не показывается.",
    "en": " The rule book is due for review, so no exact countdown is shown.",
    "sk": " Príručka pravidiel čaká na revíziu, preto sa presné odpočítavanie nezobrazuje.",
}

LOOKAHEAD_MINUTES = 240   # do not announce deadlines further away than this
DUE_MINUTES = 15          # a reminder is "due" inside this window
NOTIFY_MINUTES = 20       # the chat states a deadline by itself inside this window
PASSED_GRACE_MINUTES = 5  # keep a deadline that has just passed

MATCH, NO_MATCH, UNKNOWN = "match", "no_match", "unknown"
_VERDICT_ORDER = {MATCH: 0, UNKNOWN: 1, NO_MATCH: 2}

ALL_AIRPORTS_PLACEHOLDER = "not_explicitly_covered_by_other_rules"
PRIORITY_RANK = {"airport_specific_rule": 90, "airport_override": 80, "status_override": 70,
                 "destination_region_override_of_general_short_medium_rule": 60,
                 "domestic_country_override": 55, "country_exception": 50}
DEFAULT_PRIORITY = 10
# Keys that describe the rule rather than restrict it.
META_SCOPE_KEYS = {"applicability", "priority", "rule_type", "kind", "unless_flight_specific_instruction",
                   "condition", "effective_from", "effective_until",
                   # "channel"/"channels" say where a process happens (counter, web, kiosk), not
                   # who it applies to; the event already implies the place, and no two rules of
                   # the same airline and event differ only by channel.
                   "channel", "channels"}
# Conditions that only mean "a more specific rule wins", which the ranking below already does.
RANKED_CONDITIONS = {"no_more_specific_airport_exception", "no_other_airport_or_flight_specific_exception"}
EXACT = "exact_published_offset"

EVENT_FAMILIES = {"checkin": ("online_checkin_closes", "airport_checkin_closes", "checkin_arrival_deadline"),
                  "baggage": ("bag_drop_closes",),
                  "boarding": ("gate_arrival_deadline", "boarding_closes", "gate_closes"),
                  "gate": ("gate_arrival_deadline", "boarding_closes", "gate_closes"),
                  "arrival": ("airport_arrival_recommended",)}


def normalize(name: str | None) -> str:
    """'Wizz Air Malta' / 'wizz-air' / 'Wizz  Air.' -> 'wizz air'."""
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def detect_language(text: str) -> str:
    """ru / sk / en from the passenger's own words (the demo languages)."""
    lowered = (text or "").lower()
    if re.search(r"[а-яё]", lowered):
        return "ru"
    if re.search(r"[áäčďéíĺľňóôŕšťúýž]", lowered) or re.search(
            r"\b(kde|kedy|kým|let|letu|odlet|brána|nástup|batožin|odbaven|registr|poschodie|som|sú|čo|ako|môžem"
            # Help and trouble, so an emergency is answered in the language it was reported in.
            r"|pomoc|pomôž|pomôžte|pomoz|pomozte|zavolaj|zavolajte|volaj|volajte|privolaj"
            r"|lekár|lekára|sestra|sestru|nevoľno|nevôľa|dieťa|dieťaťom|strati|stratil|stratila"
            r"|invalidný|vozík|vozíku|zle|mdlo|bolí|bolia)\b",
            lowered):
        return "sk"
    return "en"


def _date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _worst(left: str, right: str) -> str:
    return left if _VERDICT_ORDER[left] >= _VERDICT_ORDER[right] else right


# --------------------------------------------------------------------------- model
@dataclass(frozen=True)
class RuleContext:
    """What we know about the flight's route. ``None`` means "not confirmed"."""
    departure_airport: str = "BTS"
    domestic: bool | None = None
    schengen: bool | None = None


@dataclass(frozen=True)
class Rule:
    id: str
    event: str
    minutes: int | None
    scope: dict[str, Any]
    source_ids: tuple[str, ...]
    value_status: str
    semantics: str
    automation_eligible: bool
    evidence_status: str
    notes: tuple[str, ...]
    review_due_on: date | None
    effective_from: date | None
    effective_until: date | None
    priority: int
    specificity: int

    @property
    def rank(self) -> tuple[int, int, int]:
        return (self.priority, self.specificity, int(self.minutes is not None))

    @property
    def confidence(self) -> str:
        return "official_page" if self.evidence_status == "official_page_read" else "needs_recheck"


@dataclass(frozen=True)
class Airline:
    id: str
    name: str
    aliases: tuple[str, ...]
    rules: dict[str, tuple[Rule, ...]]
    at_bratislava: bool

    def of(self, event: str) -> tuple[Rule, ...]:
        return self.rules.get(event, ())


@dataclass(frozen=True)
class Deadline:
    event: str
    state: str            # exact | unknown | not_published | conflicting | approximate | unavailable
    minutes: int | None   # offset before scheduled departure
    rule: Rule | None = None
    reason: str = ""


def scope_verdict(scope: dict[str, Any], ctx: RuleContext) -> str:
    """match / no_match / unknown for one rule scope against what we know about the flight."""
    verdict = MATCH
    for key, value in scope.items():
        if key in META_SCOPE_KEYS:
            if key == "condition" and value not in RANKED_CONDITIONS:
                verdict = _worst(verdict, UNKNOWN)
            continue
        verdict = _worst(verdict, _key_verdict(key, value, ctx))
        if verdict == NO_MATCH:
            return NO_MATCH
    return verdict


def _key_verdict(key: str, value: Any, ctx: RuleContext) -> str:
    if key in ("departure_airports", "departure_airport"):
        airports = value if isinstance(value, (list, tuple)) else [value]
        if ALL_AIRPORTS_PLACEHOLDER in airports:
            return MATCH  # the "every airport not listed elsewhere" bucket
        return MATCH if ctx.departure_airport in airports else NO_MATCH
    if key in ("excluded_departure_airports", "departure_airports_excluded"):
        excluded = value if isinstance(value, (list, tuple)) else [value]
        return NO_MATCH if ctx.departure_airport in excluded else MATCH
    if key == "route_type":
        if value == "all":
            return MATCH
        wants_domestic = {"domestic": True, "international": False,
                          "international_or_north_cyprus": False}.get(str(value))
        if wants_domestic is None or ctx.domestic is None:
            return UNKNOWN
        return MATCH if ctx.domestic is wants_domestic else NO_MATCH
    if key in ("international_flight", "domestic_flight"):
        if ctx.domestic is None:
            return UNKNOWN
        wants_international = bool(value) if key == "international_flight" else not bool(value)
        return MATCH if wants_international is (not ctx.domestic) else NO_MATCH
    if key == "route_both_airports_in_schengen":
        if ctx.schengen is None:
            return UNKNOWN
        return MATCH if ctx.schengen is bool(value) else NO_MATCH
    if key == "all_flights":
        return MATCH if value else NO_MATCH
    return UNKNOWN  # cabin, status, channels, duration, destination region...: not confirmable


def _rule(raw: dict[str, Any]) -> Rule:
    scope = dict(raw.get("scope") or {})
    priority = PRIORITY_RANK.get(str(scope.get("priority")), DEFAULT_PRIORITY)
    if scope.get("departure_airports") == [ALL_AIRPORTS_PLACEHOLDER]:
        priority = 0
    specificity = sum(1 for key in scope if key not in META_SCOPE_KEYS) - int(priority == 0)
    return Rule(
        id=raw["id"], event=raw["event"], minutes=raw.get("minutes_before_scheduled_departure"),
        scope=scope, source_ids=tuple(raw.get("source_ids") or ()),
        value_status=raw.get("value_status", "unknown_exact_value"),
        semantics=raw.get("semantics", "unknown"),
        automation_eligible=bool(raw.get("automation_eligible")),
        evidence_status=raw.get("evidence_status", ""),
        notes=tuple(raw.get("notes_ru") or ()),
        review_due_on=_date(raw.get("review_due_on")), effective_from=_date(raw.get("effective_from")),
        effective_until=_date(raw.get("effective_until")),
        priority=priority, specificity=max(specificity, 0),
    )


class AviaRules:
    """The rule book: airlines by name/alias, deadlines per event."""

    def __init__(self, document: dict[str, Any]):
        self.version = str(document.get("schema_version", ""))
        self.checked_on = document.get("checked_on")
        self.review_due_on = _date(document.get("review_due_on"))
        self.data_kind = document.get("data_kind")
        self.sources: dict[str, dict[str, Any]] = {
            s["id"]: {"id": s["id"], "title": s.get("title") or s["id"], "url": s.get("url"),
                      "checked": s.get("checked_on"), "publisher": s.get("publisher_host")}
            for s in document.get("sources", [])
        }
        self._airlines: dict[str, Airline] = {}
        for raw in document.get("airlines", []):
            rules: dict[str, list[Rule]] = {}
            for raw_rule in raw.get("rules", []):
                rules.setdefault(raw_rule["event"], []).append(_rule(raw_rule))
            airline = Airline(
                id=raw["id"], name=raw.get("name") or raw["id"],
                aliases=tuple(raw.get("aliases") or ()),
                rules={event: tuple(items) for event, items in rules.items()},
                at_bratislava=bool((raw.get("bratislava") or {}).get("associations")),
            )
            for key in {airline.id, airline.name, *airline.aliases}:
                self._airlines.setdefault(normalize(key), airline)

    def __len__(self) -> int:
        return len({airline.id for airline in self._airlines.values()})

    def airline(self, name: str | None) -> Airline | None:
        return self._airlines.get(normalize(name))

    def is_stale(self, today: date | None = None) -> bool:
        """True once the snapshot is past its own review date: no exact countdowns then."""
        if self.review_due_on is None:
            return False
        return (today or date.today()) > self.review_due_on

    # ------------------------------------------------------------------ resolve
    def deadline(self, airline: Airline | None, event: str, ctx: RuleContext,
                 today: date | None = None) -> Deadline:
        if airline is None:
            return Deadline(event, "not_published", None, None, "the airline is not in the rule book")
        rules = airline.of(event)
        if not rules:
            return Deadline(event, "not_published", None, None, "the airline publishes no rule here")

        verdicts = [(scope_verdict(rule.scope, ctx), rule) for rule in rules]
        matched = [rule for verdict, rule in verdicts if verdict == MATCH]
        if not matched:
            if any(verdict == UNKNOWN for verdict, _ in verdicts):
                return Deadline(event, "unknown", None, None,
                                "this flight's scope (cabin, status, route or duration) is not confirmed")
            return Deadline(event, "unknown", None, None, "no published rule covers this flight")

        best = max(rule.rank for rule in matched)
        top = [rule for rule in matched if rule.rank == best]
        values = {(rule.minutes, rule.value_status) for rule in top}
        if len(values) > 1:
            return Deadline(event, "conflicting", None, top[0],
                            "the published rules disagree and need confirmation")
        rule = top[0]

        if self.is_stale(today) or (rule.review_due_on and (today or date.today()) > rule.review_due_on):
            return Deadline(event, "unknown", None, rule, "the rule book is due for review")
        if rule.effective_until and (today or date.today()) > rule.effective_until:
            return Deadline(event, "unknown", None, rule, "the rule has expired")
        if rule.effective_from and (today or date.today()) < rule.effective_from:
            return Deadline(event, "unknown", None, rule, "the rule is not in force yet")
        if rule.value_status == "service_unavailable":
            return Deadline(event, "unavailable", None, rule, "the airline offers this service nowhere here")
        if rule.value_status != EXACT or rule.minutes is None:
            return Deadline(event, "approximate", None, rule, f"value status is {rule.value_status}")
        if not rule.automation_eligible:
            return Deadline(event, "unknown", None, rule, "the source forbids an automatic reminder")
        return Deadline(event, "exact", int(rule.minutes), rule)


@lru_cache(maxsize=4)
def load_rules(path: str | Path | None = None) -> AviaRules | None:
    """Read the rule book once; ``None`` when the data file is not installed."""
    file = JsonFile(Path(path) if path else RULES_FILE)
    if not file.exists():
        return None
    return AviaRules(file.read())


def source_catalogue(rules: AviaRules, ids: Iterable[str]) -> list[dict[str, Any]]:
    """Full source records for rule ids (the app's SourceCatalog has no airline sources)."""
    return [rules.sources[i] for i in dict.fromkeys(ids) if i in rules.sources]


def route_context(flight: Flight, departure_airport: str = "BTS") -> RuleContext:
    country = (flight.country or "").strip()
    known = bool(country) and country.lower() != "unknown"
    # On the BTS board a departure is domestic only when it stays in Slovakia.
    domestic = (country.lower() in ("slovakia", "slovensko")) if known else None
    return RuleContext(departure_airport=departure_airport, domestic=domestic, schengen=flight.schengen)


# ----------------------------------------------------------------------- reminders
@dataclass(frozen=True)
class Reminder:
    event: str
    kind: str
    at: str
    at_iso: str
    minutes_left: int
    offset_minutes: int | None
    state: str
    message: str
    basis: str
    place_id: str | None = None
    place_name: str | None = None
    floor_id: str | None = None
    rule_id: str | None = None
    confidence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {key: value for key, value in self.__dict__.items()}


class FlightReminders:
    """Deadlines of one flight as a timeline plus the reminders that are due now."""

    def __init__(self, rules: AviaRules, places: "PlaceService | None" = None,
                 lookahead_minutes: int = LOOKAHEAD_MINUTES):
        self.rules = rules
        self.places = places
        self.lookahead_minutes = lookahead_minutes

    # -- helpers ---------------------------------------------------------------
    def _place(self, kind: str, flight: Flight) -> tuple[str | None, str | None, str | None]:
        if kind == "gate":
            return flight.gate_place_id, flight.gate, None
        if kind == "counter" and self.places is not None:
            counters = self.places.search(category="checkin")
            if counters:
                place = counters[0]
                return place.id, place.name, place.floor_id
        return None, None, None

    @staticmethod
    def _floor_number(floor_id: str | None) -> str | None:
        digits = re.sub(r"\D", "", floor_id or "")
        return digits or None

    def _where(self, kind: str, flight: Flight, language: str, place_name: str | None,
               floor_id: str | None) -> str:
        template = WHERE_TEXT.get(kind, {}).get(language, "")
        if not template:
            return ""
        gate = flight.gate or place_name or "—"
        floor = self._floor_number(floor_id)
        floor_text = FLOOR_TEXT.get(language, "").format(n=floor) if (kind == "gate" and floor) else ""
        return template.format(gate=gate, floor=floor_text)

    # -- public ----------------------------------------------------------------
    def plan(self, flight: Flight, now: datetime, language: str = "ru",
             departure_airport: str = "BTS", event: str | None = None) -> dict[str, Any]:
        airline = self.rules.airline(flight.airline)
        ctx = route_context(flight, departure_airport)
        wanted = self._events(event)
        deadlines: list[Reminder] = []
        unresolved: list[dict[str, Any]] = []
        source_ids: list[str] = []

        if flight.type != "departure":
            return self._result(flight, airline, language, [], [],
                                [{"event": "all", "state": "not_applicable",
                                  "reason": "published airline deadlines are about departures"}], [])
        if flight.status == "cancelled":
            # A cancelled flight has no check-in or boarding cut-off left to meet. Listing them
            # would tell the passenger to hurry to a gate for a flight that will not operate.
            return self._result(flight, airline, language, [], [],
                                [{"event": "all", "state": "not_applicable",
                                  "reason": "the flight is cancelled"}], [], self._notes(flight, language))

        for name in EVENTS:
            if wanted and name not in wanted:
                continue
            deadline = self.rules.deadline(airline, name, ctx, now.date())
            if deadline.state != "exact":
                unresolved.append({"event": name, "state": deadline.state, "reason": deadline.reason,
                                   "rule_id": deadline.rule.id if deadline.rule else None})
                continue
            at = flight.scheduled - timedelta(minutes=deadline.minutes or 0)
            minutes_left = int((at - now).total_seconds() // 60)
            if minutes_left < -PASSED_GRACE_MINUTES:
                unresolved.append({"event": name, "state": "passed",
                                   "reason": "the deadline is already behind this flight"})
                continue
            kind, where = EVENT_KIND[name]
            place_id, place_name, floor_id = self._place(where, flight)
            deadlines.append(Reminder(
                event=name, kind=kind, at=at.strftime("%H:%M"), at_iso=at.isoformat(timespec="minutes"),
                minutes_left=minutes_left, offset_minutes=deadline.minutes,
                state=self._state(minutes_left), message="", basis="airline_policy",
                place_id=place_id, place_name=place_name, floor_id=floor_id,
                rule_id=deadline.rule.id if deadline.rule else None,
                confidence=deadline.rule.confidence if deadline.rule else None,
            ))
            if deadline.rule:
                source_ids += list(deadline.rule.source_ids)

        if not wanted or "boarding_opens" in wanted:
            opened = self._boarding_open(flight, now)
            if opened is not None:
                deadlines.append(opened)
                deadlines.sort(key=lambda item: item.at_iso)

        reminders = [item for item in deadlines if item.minutes_left <= self.lookahead_minutes]
        notes = self._notes(flight, language)
        return self._result(flight, airline, language, [self._with_message(r, flight, language)
                                                        for r in deadlines],
                            [self._with_message(r, flight, language) for r in reminders],
                            unresolved, source_ids, notes)

    def _result(self, flight: Flight, airline: Airline | None, language: str,
                deadlines: list[Reminder], reminders: list[Reminder],
                unresolved: list[dict[str, Any]], source_ids: list[str],
                notes: list[str] | None = None) -> dict[str, Any]:
        return {
            "flight_id": flight.flight_id, "airline": flight.airline,
            "airline_id": airline.id if airline else None,
            "airline_in_rule_book": airline is not None,
            "at_bratislava": airline.at_bratislava if airline else False,
            "scheduled": flight.scheduled.isoformat(timespec="minutes"),
            "time_reference": "scheduled_departure_local_time",
            "delay_minutes": flight.delay_minutes,
            "language": language,
            "deadlines": [item.to_dict() for item in deadlines],
            "reminders": [item.to_dict() for item in reminders],
            "unresolved": unresolved,
            "notes": notes or [],
            "rules_checked_on": self.rules.checked_on,
            "rules_review_due_on": self.rules.review_due_on.isoformat() if self.rules.review_due_on else None,
            "source_ids": list(dict.fromkeys(source_ids)),
            "sources": source_catalogue(self.rules, source_ids),
        }

    def _notes(self, flight: Flight, language: str) -> list[str]:
        notes = []
        if flight.delay_minutes:
            notes.append({"ru": "Сроки взяты из правил авиакомпании и считаются от планового времени вылета, "
                                "а не от задержанного.",
                          "en": "Deadlines are airline policy and count from the scheduled departure, "
                                "not the delayed one.",
                          "sk": "Lehoty sú pravidlom spoločnosti a počítajú sa z plánovaného odletu, "
                                "nie zo zdržania."}.get(language, ""))
        if flight.status == "cancelled":
            notes.append({"ru": "Рейс отменён: правила регистрации и посадки к нему больше не применяются.",
                          "en": "The flight is cancelled, so its check-in and boarding deadlines no longer apply.",
                          "sk": "Let je zrušený, lehoty odbavenia a nástupu už neplatia."}.get(language, ""))
        return [note for note in notes if note]

    def _boarding_open(self, flight: Flight, now: datetime) -> Reminder | None:
        """Boarding opening is not in the rule book: it comes from the (simulated) board."""
        if flight.status == "cancelled" or flight.boarding_start is None:
            return None
        minutes_left = int((flight.boarding_start - now).total_seconds() // 60)
        if minutes_left < -PASSED_GRACE_MINUTES:
            return None
        place_id, place_name, floor_id = self._place("gate", flight)
        return Reminder(event="boarding_opens", kind="opens", at=flight.boarding_start.strftime("%H:%M"),
                        at_iso=flight.boarding_start.isoformat(timespec="minutes"),
                        minutes_left=minutes_left, offset_minutes=None,
                        state=self._state(minutes_left), message="", basis="boarding_window",
                        place_id=place_id, place_name=place_name, floor_id=floor_id,
                        rule_id=None, confidence=None)

    @staticmethod
    def _state(minutes_left: int) -> str:
        if minutes_left < 0:
            return "passed"
        return "due" if minutes_left <= DUE_MINUTES else "upcoming"

    def _with_message(self, reminder: Reminder, flight: Flight, language: str) -> Reminder:
        airline = flight.airline
        text = EVENT_TEXT.get(reminder.event, {}).get(language, "")
        message = text.format(at=reminder.at, offset=reminder.offset_minutes or 0, airline=airline)
        _, where = EVENT_KIND.get(reminder.event, (reminder.kind, "gate"))
        where_text = self._where(where, flight, language, reminder.place_name, reminder.floor_id)
        if where_text:
            message = f"{message} {where_text}"
        if reminder.confidence == "official_page":
            message += CONFIDENCE_TEXT.get(language, "")
        elif reminder.confidence == "needs_recheck":
            message += RECHECK_TEXT.get(language, "")
        return Reminder(**{**reminder.__dict__, "message": message})

    # -- rendering -------------------------------------------------------------
    @staticmethod
    def notifications(plan: dict[str, Any], within: int = NOTIFY_MINUTES) -> list[dict[str, Any]]:
        """The deadlines the chat may state on its own initiative (close enough to matter)."""
        return [item for item in plan.get("reminders") or []
                if item["minutes_left"] <= within and item["state"] != "passed"]

    @staticmethod
    def summary_lines(plan: dict[str, Any], limit: int = 6) -> list[str]:
        """Timeline lines 'HH:MM — label' for the model and for the chat bubble."""
        lines = []
        for item in (plan.get("deadlines") or [])[:limit]:
            label = EVENT_LABEL.get(item["event"], {}).get(plan.get("language", "ru"), item["event"])
            suffix = ""
            if item["state"] == "passed":
                suffix = {"ru": " (уже прошло)", "en": " (already passed)",
                          "sk": " (už prešlo)"}.get(plan.get("language", "ru"), "")
            lines.append(f"{item['at']} — {label}{suffix}")
        return lines

    @staticmethod
    def banner(plan: dict[str, Any], exclude_at: Iterable[str] = ()) -> str:
        """One-paragraph chat announcement for the reminders that are due right now.

        Returned empty when nothing is close, so the chat stays silent by default.
        ``exclude_at`` drops times the reply already states, so nothing is said twice.
        """
        skip = set(exclude_at)
        urgent = [item for item in FlightReminders.notifications(plan) if item["at"] not in skip]
        if not urgent:
            return ""
        return " ".join(item["message"] for item in urgent)

    @staticmethod
    def _events(event: str | None) -> set[str] | None:
        if not event:
            return None
        name = event.strip().lower()
        if name in EVENT_FAMILIES:
            return set(EVENT_FAMILIES[name])
        if name in EVENTS or name == "boarding_opens":
            return {name}
        return None
