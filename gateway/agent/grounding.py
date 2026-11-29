"""Grounding: before the model is asked anything, the server fetches the facts the
question obviously needs (selected flight, matching info topic, places, a route).

Small local models (llama3.2 3B) often skip tool calls and answer from memory, e.g. ask
for a flight number although one is selected. Pre-fetched facts fix that: the model gets
them in its first message and only calls tools for what is still missing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from gateway.agent.helpdesk import detect_request, lost_baggage, mentions_baggage
from gateway.agent.tools import PassengerContext, ToolRegistry
from gateway.services import InfoService

# Words that show what a question is about (English and Slovak; Slovak also without diacritics).
FLIGHT_WORDS = ("flight", "gate", "boarding", "delay", "cancel", "let ", "brána", "nástup",
                "letu", "letí", "odlet", "prílet", "stav", "východ", "nástupn", "meškan", "zrušen", "môj let",
                # Check-in questions are about the passenger's own flight: show its card too.
                "check-in", "checkin", "check in", "odbaven", "registráci")
# Questions about check-in, bag drop and boarding cut-offs, where the airline rule book answers.
# STRONG words name the process itself; WEAK words only make sense together with flight words.
DEADLINE_WORDS = ("check-in", "checkin", "check in", "bag drop", "drop off my bag", "drop my bag",
                  "baggage", "counter", "desk", "closes", "closing", "deadline",
                  "registráci", "registrac", "odbaven", "batožin", "batozin", "pult", "zatvár",
                  "zatvar")
DEADLINE_WEAK_WORDS = ("how long", "how much time", "what time", "will i make it",
                       "kedy", "koľko", "kolko", "stíham", "stiham", "o koľkej", "o kolkej")
WHERE_WORDS = ("where", "how do i get", "nearest", "route", "kde", "najbli", "ako sa dostanem", "ako sa dostať", "ako nájdem", "kde nájdem", "trasa", "cesta k")
MOVEMENT_AID_WORDS = ("wheelchair", "kočík", "kocik", "invalid", "imobil",
                      "hendikep", "prm", "assistance", "asisten", "stroller", "pram", "vozík", "vozik", "barl", "nevidiac")
CATEGORY_WORDS: dict[str, tuple[str, ...]] = {
    "pharmacy": ("pharmacy", "lekár", "lekar", "medicín", "lieky", "liek "),
    "cafe": ("cafe", "coffee", "food", "eat",
             "restaurant", "kaviar", "jedlo", "jedla", "najem", "jedenie", "občerstven", "reštaurác"),
    "toilet": ("toilet", "restroom", "wc", "záchod", "toalet", "toaleta"),
    "atm": ("atm", "cash", "bankomat"),
    "exchange": ("exchange", "currency", "zmeneň", "zmenár"),
    "shop": ("duty free", "shop", "obchod", "nákup", "suvenír", "suvenir", "potraviny"),
    "info": ("information desk", "info desk", "informác"),
    "taxi": ("taxi", "taxík"),
    "bus": ("bus", "autobus", "mhd"),
    "baggage": ("baggage", "luggage belt", "batožin", "kufor", "kufre"),
    "lost_and_found": ("lost", "stratené", "stratil", "stratila", "nájden"),
    "smoking": ("smok", "fajč"),
}

# Extra words per information topic. data/info.json has its own keywords; these cover the
# words passengers actually use in the two demo languages (Slovak is often missing there).
TOPIC_WORDS: dict[str, tuple[str, ...]] = {
    "liquids": ("liquid", "100 ml", "tekutin", "liek", "voda", "water", "perfum", "parfum", "krém", "šampón", "sampon", "nápoj"),
    "security": ("screening", "kontrol", "bezpečnostn", "kontrola", "rám"),
    "left_luggage": ("left luggage", "luggage storage",
                     "úschov", "uschov", "lockers", "odlož"),
    "pharmacy": ("pharmac", "lekáreň", "lekar"),
    "money": ("atm", "currency", "bankomat", "zmenár", "zmeneň"),
    "reduced_mobility": ("wheelchair", "kočík", "kocik", "invalid", "imobil", "prm",
                         "hendikep", "asisten", "stroller", "vozík", "vozik"),
    "flight_cancelled": ("cancel", "zruš", "zrus", "refund", "vráten", "rebook"),
    "flight_delayed": ("delay", "delayed", "meškan", "meskan", "zmeškan"),
    "transport_city": ("bus", "autobus", "taxi", "city", "centre", "center", "downtown", "centra",
                       "dostan", "mesto", "doprav", "vlak", "train", "do mesta", "centrum", "stanic"),
    "airport_hours": ("open", "hours", "otvoren",
                      "zatvoren", "24/7", "otváracie", "kedy otvár", "nonstop"),
}

COUNTRY_WORDS: dict[str, tuple[str, ...]] = {
    "France": ("france", "franc", "francúz"), "Germany": ("germany", "nemeck"),
    "Italy": ("italy", "talian"), "Spain": ("spain", "španiel"),
    "Greece": ("greece", "gréck"), "United Kingdom": ("uk ", "britain", "anglick"),
    "Poland": ("poland", "poľsk"), "Czech Republic": ("czech", "česk"),
    "Croatia": ("croatia", "chorvát"), "Israel": ("israel", "izrael"),
    "Turkey": ("turkey", "turec"), "Cyprus": ("cyprus", "cyper"), "Malta": ("malta",),
    "Ireland": ("ireland", "írsk"), "Norway": ("norway", "nórsk"),
    "Belgium": ("belgium", "belgick"), "Slovakia": ("slovakia", "slovensk"),
    "Romania": ("romania", "rumun"), "Bulgaria": ("bulgaria", "bulhar"),
    "United Arab Emirates": ("emirates", "uae"), "Netherlands": ("netherlands", "holand"),
    "Slovenia": ("slovenia", "slovinsk"), "Kosovo": ("kosovo", "pristin"),
}

CITY_WORDS: dict[str, tuple[str, ...]] = {
    "London": ("london", "londýn"), "Rome": ("rome", "rím"), "Milan": ("milan",),
    "Barcelona": ("barcelona",), "Athens": ("athens", "atény"), "Prague": ("prague", "praha"),
    "Dublin": ("dublin",), "Madrid": ("madrid",), "Paris": ("paris", "paríž"),
    "Brussels": ("brussels", "brusel"), "Warsaw": ("warsaw", "varšav"),
    "Alicante": ("alicante",), "Málaga": ("malaga", "málag"), "Oslo": ("oslo",),
    "Košice": ("kosice", "košic"), "Tel Aviv": ("tel aviv",),
    "Istanbul": ("istanbul", "istanbul"), "Leipzig": ("leipzig", "lipsk"),
    "Munich": ("munich", "mníchov"), "Thessaloniki": ("thessaloniki", "solún"),
    "Bari": ("bari",), "Brescia": ("brescia",), "Palermo": ("palermo",),
    "Paphos": ("paphos", "pafos"), "Nice": ("nice",), "Sofia": ("sofia",),
    "Zagreb": ("zagreb",), "Pristina": ("pristina", "prištin"),
    "Manchester": ("manchester",), "Maastricht": ("maastricht",),
    "Poprad-Tatry": ("poprad",), "Maribor": ("maribor",), "Pula": ("pula",),
    "Basel-Mulhouse": ("basel",), "Lamezia Terme": ("lamezia",),
    "Brașov": ("brasov",), "Abu Dhabi": ("abu dhabi",),
}


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(w in text for w in words)


FOLLOW_UP_STARTS = ("and ", "or ", "what about",
                    "how about", "a ", "a čo", "a co", "čo tak", "co tak", "a keď", "a ked")


def is_follow_up(text: str) -> bool:
    """Short or connective-led question that only makes sense with the previous turn."""
    stripped = text.strip()
    if stripped.startswith(FOLLOW_UP_STARTS):
        return True
    return len(stripped.split()) <= 3


@dataclass
class PlannedCall:
    name: str
    arguments: dict[str, Any]
    show_in_ui: bool = True


class Grounder:
    def __init__(self, tools: ToolRegistry, info: InfoService):
        self.tools, self.info = tools, info

    def topics(self, text: str) -> list[str]:
        """Info topics for a question: data/info.json keywords plus the extra word lists."""
        found = [t.id for t in self.info.search(text)]
        for topic, words in TOPIC_WORDS.items():
            if topic not in found and _has(text, words):
                found.append(topic)
        return found

    def plan(self, message: str, ctx: PassengerContext,
             history: list[dict[str, str]] | None = None) -> list[PlannedCall]:
        text = f" {message.lower()} "
        known = set(self.topics(text)) | {c for c, words in CATEGORY_WORDS.items() if _has(text, words)}
        if history and not known and is_follow_up(message):
            # "And how long is the ride?" carries no subject of its own: keep the one from the last turn.
            previous = " ".join(t["text"] for t in history if t["role"] == "user")[-400:].lower()
            if previous:
                text = f" {previous} {text} "
        about_flight = _has(text, FLIGHT_WORDS)
        asks_where = _has(text, WHERE_WORDS)
        knows_location = bool(ctx.location_place_id or (ctx.floor_id and ctx.x is not None))
        calls: list[PlannedCall] = []

        # Someone asking for help must never be answered with a tool search first: the ticket is
        # opened from the passenger's own words, before the model is asked anything. The words
        # "I'm lost"/"stratil som sa" also live in CATEGORY_WORDS, so nothing else is planned here:
        # the model can still call a tool itself after the ticket exists.
        help_category = detect_request(message)
        if help_category is not None and "call_help" in self.tools:
            return [PlannedCall("call_help", {"category": help_category, "note": message.strip()})]

        # "I lost my luggage" is not an emergency: the passenger goes to the Lost & Found counter.
        if lost_baggage(text.lower()) or mentions_baggage(text):
            calls.append(PlannedCall("find_places", {"category": "lost_and_found"}))
            if knows_location:
                calls.append(PlannedCall("get_route", {"category": "lost_and_found"}))
            return calls

        kind = "arrival" if _has(text, ("arriv", "prílet", "prilet")) else "departure"
        city = next((c for c, words in CITY_WORDS.items() if _has(text, words)), None)
        country = None if city else next((c for c, words in COUNTRY_WORDS.items() if _has(text, words)), None)
        if city or country:
            key = {"city": city} if city else {"country": country}
            calls.append(PlannedCall("search_flights", {**key, "type": kind}))
            about_flight = False  # a list question, not about the passenger's own flight

        mentioned = re.findall(r"\b([a-z]{2,3}\s?\d{2,4}[a-z]?)\b", text)
        flight_id = mentioned[0].replace(" ", "") if mentioned else ctx.flight_id
        if flight_id:
            # The selected flight is always useful context; show its card only if asked about.
            calls.append(PlannedCall("get_flight", {"flight_id": flight_id}, show_in_ui=about_flight))

        for topic in self.topics(text)[:2]:
            calls.append(PlannedCall("get_info", {"topic": topic}))
        needs_assistance = ctx.wheelchair or _has(text, MOVEMENT_AID_WORDS)
        if needs_assistance and not any(c.arguments.get("topic") == "reduced_mobility" for c in calls):
            calls.append(PlannedCall("get_info", {"topic": "reduced_mobility"}))

        for category, words in CATEGORY_WORDS.items():
            if _has(text, words):
                calls.append(PlannedCall("find_places", {"category": category}))
                if asks_where and knows_location:
                    calls.append(PlannedCall("get_route", {"category": category}))
                break

        if flight_id and knows_location and _has(text, ("gate", "brána", "východ", "ako sa dostanem", "how do i get")):
            calls.append(PlannedCall("get_route", {"to_flight_gate": flight_id}))
        # Airline deadlines are only useful together with a flight: "my flight" counts, a bare
        # "check-in" does not, so a generic check-in question does not pull in a random flight.
        asks_deadline = _has(text, DEADLINE_WORDS) or (
            about_flight and _has(text, DEADLINE_WEAK_WORDS))
        if flight_id and asks_deadline and "get_flight_rules" in self.tools:
            # show_in_ui=False: the flight card already comes from get_flight above.
            calls.append(PlannedCall("get_flight_rules", {"flight_id": flight_id}, show_in_ui=False))
        return calls
