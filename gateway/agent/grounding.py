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

from gateway.agent.helpdesk import detect_request, lost_baggage
from gateway.agent.tools import PassengerContext, ToolRegistry
from gateway.services import InfoService

# Words that show what a question is about (Russian stems, English, Slovak).
FLIGHT_WORDS = ("рейс", "гейт", "выход", "посадк", "вылет", "задерж", "отмен", "мой самол",
                "flight", "gate", "boarding", "delay", "cancel", "let ", "brána", "nástup",
                "letu", "letí", "odlet", "prílet", "stav",
                # Check-in questions are about the passenger's own flight: show its card too.
                "регистрац", "check-in", "checkin", "check in", "odbaven", "registráci")
# Questions about check-in, bag drop and boarding cut-offs, where the airline rule book answers.
# STRONG words name the process itself; WEAK words only make sense together with flight words.
DEADLINE_WORDS = ("регистрац", "регистрир", "сдать багаж", "сдачи багаж", "стойк", "багаж",
                  "закрыва", "закрыт", "дедлайн", "check-in", "checkin", "check in", "bag drop",
                  "baggage", "counter", "desk", "closes", "closing", "deadline",
                  "registráci", "registrac", "odbaven", "batožin", "batozin", "pult", "zatvár",
                  "zatvar")
DEADLINE_WEAK_WORDS = ("во сколько", "успе", "сколько осталось", "how long", "how much time",
                       "kedy", "koľko", "kolko", "stíham", "stiham")
WHERE_WORDS = ("где", "как пройти", "как дойти", "как найти", "ближайш", "дорог", "маршрут",
               "where", "how do i get", "nearest", "route", "kde", "najbli", "ako sa dostanem",
               "как добраться", "как доехать", "подскаж")
MOVEMENT_AID_WORDS = ("коляск", "wheelchair", "kočík", "kocik", "invalid", "imobil",
                      "hendikep", "prm", "assistance", "asisten", "stroller", "pram")
CATEGORY_WORDS: dict[str, tuple[str, ...]] = {
    "pharmacy": ("аптек", "лекарств", "pharmacy", "lekár", "lekar", "medicín"),
    "cafe": ("кафе", "кофе", "поесть", "еда", "ресторан", "перекус", "cafe", "coffee", "food", "eat",
             "restaurant", "kaviar", "jedlo", "jedla", "najem", "jedenie", "občerstven", "reštaurác"),
    "toilet": ("туалет", "уборн", "toilet", "restroom", "wc", "záchod", "toalet"),
    "atm": ("банкомат", "наличн", "atm", "cash", "bankomat"),
    "exchange": ("обмен", "валют", "exchange", "currency", "zmeneň", "zmenár"),
    "shop": ("магазин", "duty free", "сувенир", "shop", "obchod", "nákup"),
    "info": ("информац", "справочн", "information desk", "info desk", "informác"),
    "taxi": ("такси", "taxi", "taxík"),
    "bus": ("автобус", "bus", "autobus", "mhd"),
    "baggage": ("багаж", "лент", "baggage", "luggage belt", "batožin"),
    "lost_and_found": ("потерял", "потерян", "lost", "stratené", "stratil"),
    "smoking": ("покурить", "курить", "smok", "fajč"),
}

# Extra words per information topic. data/info.json has its own keywords; these cover the
# words passengers actually use in the three demo languages (Slovak is often missing there).
TOPIC_WORDS: dict[str, tuple[str, ...]] = {
    "liquids": ("жидкост", "liquid", "100 ml", "tekutin", "liek", "voda", "water", "perfum", "parfum",
                "крем", "шампун"),
    "security": ("досмотр", "screening", "kontrol", "bezpečnostn", "рамк"),
    "left_luggage": ("камера хранения", "камеру хранения", "left luggage", "luggage storage",
                     "úschov", "uschov", "lockers", "odlož"),
    "pharmacy": ("аптек", "pharmac", "lekáreň", "lekar"),
    "money": ("банкомат", "atm", "обмен", "валют", "currency", "bankomat", "zmenár", "zmeneň"),
    "reduced_mobility": ("коляск", "wheelchair", "kočík", "kocik", "invalid", "imobil", "prm",
                         "hendikep", "asisten", "stroller"),
    "flight_cancelled": ("отмен", "cancel", "zruš", "zrus", "refund", "vráten", "rebook", "возврат"),
    "flight_delayed": ("задерж", "delay", "delayed", "meškan", "meskan", "zmeškan"),
    "transport_city": ("автобус", "bus", "autobus", "такси", "taxi", "центр", "город", "доехать",
                       "добрат", "как добраться", "city", "centre", "center", "downtown", "centra",
                       "dostan", "mesto", "doprav", "vlak", "train"),
    "airport_hours": ("часы работы", "во сколько", "открыт", "закрыт", "open", "hours", "otvoren",
                      "zatvoren", "24/7"),
}

COUNTRY_WORDS: dict[str, tuple[str, ...]] = {
    "France": ("франц", "france", "franc", "francúz"), "Germany": ("герман", "germany", "nemeck"),
    "Italy": ("итал", "italy", "talian"), "Spain": ("испан", "spain", "španiel"),
    "Greece": ("греци", "greece", "gréck"), "United Kingdom": ("великобритан", "англи", "uk ", "britain", "anglick"),
    "Poland": ("польш", "poland", "poľsk"), "Czech Republic": ("чехи", "czech", "česk"),
    "Croatia": ("хорват", "croatia", "chorvát"), "Israel": ("израил", "israel", "izrael"),
    "Turkey": ("турци", "turkey", "turec"), "Cyprus": ("кипр", "cyprus", "cyper"), "Malta": ("мальт", "malta"),
    "Ireland": ("ирланд", "ireland", "írsk"), "Norway": ("норвег", "norway", "nórsk"),
    "Belgium": ("бельги", "belgium", "belgick"), "Slovakia": ("словаки", "slovakia", "slovensk"),
    "Romania": ("румын", "romania", "rumun"), "Bulgaria": ("болгар", "bulgaria", "bulhar"),
    "United Arab Emirates": ("эмират", "оаэ", "emirates", "uae"), "Netherlands": ("нидерланд", "голланд", "netherlands", "holand"),
    "Slovenia": ("словени", "slovenia", "slovinsk"), "Kosovo": ("косов", "kosovo", "pristin"),
}

CITY_WORDS: dict[str, tuple[str, ...]] = {
    "London": ("лондон", "london", "londýn"), "Rome": ("рим", "rome", "rím"), "Milan": ("милан", "milan"),
    "Barcelona": ("барселон", "barcelona"), "Athens": ("афин", "athens", "atény"), "Prague": ("праг", "prague", "praha"),
    "Dublin": ("дублин", "dublin"), "Madrid": ("мадрид", "madrid"), "Paris": ("париж", "paris", "paríž"),
    "Brussels": ("брюссел", "brussels", "brusel"), "Warsaw": ("варшав", "warsaw", "varšav"),
    "Alicante": ("аликанте", "alicante"), "Málaga": ("малаг", "malaga", "málag"), "Oslo": ("осло", "oslo"),
    "Košice": ("кошиц", "kosice", "košic"), "Tel Aviv": ("тель-авив", "тель авив", "tel aviv"),
    "Istanbul": ("стамбул", "istanbul", "istanbul"), "Leipzig": ("лейпциг", "leipzig", "lipsk"),
    "Munich": ("мюнхен", "munich", "mníchov"), "Thessaloniki": ("салоник", "thessaloniki", "solún"),
    "Bari": ("бари", "bari"), "Brescia": ("брешиа", "brescia"), "Palermo": ("палермо", "palermo"),
    "Paphos": ("пафос", "paphos", "pafos"), "Nice": ("ницц", "nice"), "Sofia": ("софи", "sofia"),
    "Zagreb": ("загреб", "zagreb"), "Pristina": ("приштин", "pristina", "prištin"),
    "Manchester": ("манчестер", "manchester"), "Maastricht": ("маастрихт", "maastricht"),
    "Poprad-Tatry": ("попрад", "poprad"), "Maribor": ("марибор", "maribor"), "Pula": ("пула", "pula"),
    "Basel-Mulhouse": ("базель", "basel"), "Lamezia Terme": ("ламеция", "lamezia"),
    "Brașov": ("брашов", "brasov"), "Abu Dhabi": ("абу-даби", "abu dhabi"),
}


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(w in text for w in words)


FOLLOW_UP_STARTS = ("а ", "аесли", "и ", "или ", "ещё ", "еще ", "and ", "or ", "what about",
                    "how about", "a ", "a čo", "a co", "čo tak", "co tak", "a keď", "a ked")


def _is_follow_up(text: str) -> bool:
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
        if history and not known and _is_follow_up(message):
            # "А сколько ехать?" carries no subject of its own: keep the one from the last turn.
            previous = " ".join(t["text"] for t in history if t["role"] == "user")[-400:].lower()
            if previous:
                text = f" {previous} {text} "
        about_flight = _has(text, FLIGHT_WORDS)
        asks_where = _has(text, WHERE_WORDS)
        knows_location = bool(ctx.location_place_id or (ctx.floor_id and ctx.x is not None))
        calls: list[PlannedCall] = []

        # Someone asking for help must never be answered with a tool search first: the ticket is
        # opened from the passenger's own words, before the model is asked anything. The words
        # "потерялся"/"lost" also live in CATEGORY_WORDS, so nothing else is planned here: the
        # model can still call a tool itself after the ticket exists.
        help_category = detect_request(message)
        if help_category is not None and "call_help" in self.tools:
            return [PlannedCall("call_help", {"category": help_category, "note": message.strip()})]

        # "Я потерял багаж" is not an emergency: the passenger goes to the Lost & Found counter.
        if lost_baggage(text.lower()):
            calls.append(PlannedCall("find_places", {"category": "lost_and_found"}))
            if knows_location:
                calls.append(PlannedCall("get_route", {"category": "lost_and_found"}))
            return calls

        kind = "arrival" if _has(text, ("прилет", "прилёт", "arriv", "откуда", "prílet", "prilet")) else "departure"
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

        if flight_id and knows_location and _has(text, ("гейт", "выход", "gate", "brána", "как пройти", "дойти")):
            calls.append(PlannedCall("get_route", {"to_flight_gate": flight_id}))
        # Airline deadlines are only useful together with a flight: "мой рейс" counts, a bare
        # "регистрация" does not, so a generic check-in question does not pull in a random flight.
        asks_deadline = _has(text, DEADLINE_WORDS) or (
            about_flight and _has(text, DEADLINE_WEAK_WORDS))
        if flight_id and asks_deadline and "get_flight_rules" in self.tools:
            # show_in_ui=False: the flight card already comes from get_flight above.
            calls.append(PlannedCall("get_flight_rules", {"flight_id": flight_id}, show_in_ui=False))
        return calls
