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

from gateway.agent.tools import PassengerContext, ToolRegistry
from gateway.services import InfoService

# Words that show what a question is about (Russian stems, English, Slovak).
FLIGHT_WORDS = ("рейс", "гейт", "выход", "посадк", "вылет", "задерж", "отмен", "мой самол",
                "flight", "gate", "boarding", "delay", "cancel", "let ", "brána", "nástup")
WHERE_WORDS = ("где", "как пройти", "как дойти", "как найти", "ближайш", "дорог", "маршрут",
               "where", "how do i get", "nearest", "route", "kde", "najbli")
CATEGORY_WORDS: dict[str, tuple[str, ...]] = {
    "pharmacy": ("аптек", "лекарств", "pharmacy", "medicine", "lekár"),
    "cafe": ("кафе", "кофе", "поесть", "еда", "ресторан", "перекус", "cafe", "coffee", "food", "eat",
             "restaurant", "kaviar", "jedlo"),
    "toilet": ("туалет", "уборн", "toilet", "restroom", "wc", "záchod"),
    "atm": ("банкомат", "наличн", "atm", "cash", "bankomat"),
    "exchange": ("обмен", "валют", "exchange", "currency", "zmeneň"),
    "shop": ("магазин", "duty free", "сувенир", "shop", "obchod"),
    "info": ("информац", "справочн", "information desk", "info desk"),
    "taxi": ("такси", "taxi"),
    "bus": ("автобус", "bus", "autobus"),
    "baggage": ("багаж", "лент", "baggage", "luggage belt", "batožin"),
    "lost_and_found": ("потерял", "потерян", "lost", "stratené"),
    "smoking": ("покурить", "курить", "smok", "fajč"),
}

COUNTRY_WORDS: dict[str, tuple[str, ...]] = {
    "France": ("франц", "france", "franc"), "Germany": ("герман", "germany", "nemeck"),
    "Italy": ("итал", "italy", "talian"), "Spain": ("испан", "spain", "španiel"),
    "Greece": ("греци", "greece", "gréck"), "United Kingdom": ("великобритан", "англи", "uk ", "britain", "anglick"),
    "Poland": ("польш", "poland", "poľsk"), "Czech Republic": ("чехи", "czech", "česk"),
    "Croatia": ("хорват", "croatia", "chorvát"), "Israel": ("израил", "israel", "izrael"),
    "Turkey": ("турци", "turkey", "turec"), "Cyprus": ("кипр", "cyprus", "cyper"), "Malta": ("мальт", "malta"),
    "Ireland": ("ирланд", "ireland", "írsk"), "Norway": ("норвег", "norway", "nórsk"),
    "Belgium": ("бельги", "belgium", "belgick"), "Slovakia": ("словаки", "slovakia", "slovensk"),
    "Romania": ("румын", "romania", "rumun"), "Bulgaria": ("болгар", "bulgaria", "bulhar"),
    "United Arab Emirates": ("эмират", "оаэ", "emirates", "uae"), "Netherlands": ("нидерланд", "голланд", "netherlands", "holand"),
    "Slovenia": ("словени", "slovenia", "slovinsk"), "Kosovo": ("косов", "kosovo"),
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
}


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(w in text for w in words)


@dataclass
class PlannedCall:
    name: str
    arguments: dict[str, Any]
    show_in_ui: bool = True


class Grounder:
    def __init__(self, tools: ToolRegistry, info: InfoService):
        self.tools, self.info = tools, info

    def plan(self, message: str, ctx: PassengerContext) -> list[PlannedCall]:
        text = f" {message.lower()} "
        about_flight = _has(text, FLIGHT_WORDS)
        asks_where = _has(text, WHERE_WORDS)
        knows_location = bool(ctx.location_place_id or (ctx.floor_id and ctx.x is not None))
        calls: list[PlannedCall] = []

        kind = "arrival" if _has(text, ("прилет", "прилёт", "arriv", "откуда")) else "departure"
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

        for topic in self.info.search(text)[:2]:
            calls.append(PlannedCall("get_info", {"topic": topic.id}))
        if ctx.wheelchair and about_flight and not any(c.arguments.get("topic") == "reduced_mobility" for c in calls):
            calls.append(PlannedCall("get_info", {"topic": "reduced_mobility"}))

        for category, words in CATEGORY_WORDS.items():
            if _has(text, words):
                calls.append(PlannedCall("find_places", {"category": category}))
                if asks_where and knows_location:
                    calls.append(PlannedCall("get_route", {"category": category}))
                break

        if flight_id and knows_location and _has(text, ("гейт", "выход", "gate", "brána", "как пройти", "дойти")):
            calls.append(PlannedCall("get_route", {"to_flight_gate": flight_id}))
        return calls
