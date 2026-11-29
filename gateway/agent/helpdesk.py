"""Emergency help tickets created from the chat.

The map screen already has a Help button that posts to /api/help. The chat has to offer the same
power in words: "я потерялся, позови на помощь", "зови на помощь", "сос". This module recognises
such a message, opens a ticket in one of five categories and writes the confirmation the
passenger sees.

Two rules from the brief shape the design:
  * the categories are equally important, so tickets are grouped by category and nothing else;
  * a passenger who called for help and then stopped answering is already in trouble, so an
    unanswered ticket becomes an emergency on its own after SILENCE_AFTER_S.

Delivery is a stub on purpose: SEND() is the single seam where the real integration goes (staff
screen, pager, messenger). It does nothing today, so nothing leaves the machine.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Literal, Optional

Category = Literal["wheelchair", "medical", "lost", "child", "other"]

# id -> (title for the passenger, hint for staff). The order is the order of the buttons.
CATEGORIES: dict[str, tuple[str, str]] = {
    "wheelchair": ("Wheelchair / reduced mobility", "Bring a wheelchair / PRM assistance"),
    "medical": ("I feel unwell", "Possible medical problem: staff and first aid now"),
    "lost": ("I'm lost, call help", "Passenger cannot find their way: guide them"),
    "child": ("Lost child / child alone", "A child is missing or alone: search now"),
    "other": ("Other", "See the passenger's note"),
}
CATEGORY_ORDER = tuple(CATEGORIES)
OPEN = ("new", "escalated")
SILENCE_AFTER_S = 120.0     # no answer for this long after a call for help -> emergency
DEDUP_S = 180.0             # "зови на помощь" twice is one passenger, not two tickets

# Passenger-facing confirmation. `{id}` is replaced with the ticket number.
CONFIRMATION: dict[str, dict[str, str]] = {
    "ru": {
        "wheelchair": "Помощь маломобильным пассажирам вызвана, заявка {id}. Сотрудник аэропорта "
                      "придёт к вам с креслом-коляской — оставайтесь на месте.",
        "medical": "Помощь вызвана, заявка {id}. Сотрудник аэропорта и первая помощь уже в пути — "
                   "оставайтесь на месте, не уходите далеко.",
        "lost": "Помощь вызвана, заявка {id}. Сотрудник аэропорта подойдёт и проводит вас — "
                "оставайтесь на месте.",
        "child": "Заявка {id} создана, помощь вызвана. Сотрудники аэропорта уже ищут ребёнка — "
                 "оставайтесь рядом с местом, где заметили пропажу.",
        "other": "Помощь вызвана, заявка {id}. Сотрудник аэропорта придёт к вам — оставайтесь на "
                 "месте и коротко скажите, что случилось.",
    },
    "en": {
        "wheelchair": "Mobility assistance has been called, ticket {id}. A staff member is coming to "
                      "you with a wheelchair — please stay where you are.",
        "medical": "Help has been called, ticket {id}. A staff member and first aid are on their way "
                   "— please stay where you are and do not walk away.",
        "lost": "Help has been called, ticket {id}. A staff member will come and guide you — please "
                "stay where you are.",
        "child": "Ticket {id} created and help called. Airport staff are already searching for the "
                 "child — please stay near the place where you noticed they were missing.",
        "other": "Help has been called, ticket {id}. A staff member is coming to you — please stay "
                 "where you are and say briefly what happened.",
    },
    "sk": {
        "wheelchair": "Pomoc pre cestujúcich so zníženou pohyblivosťou je objednaná, lístok {id}. "
                      "Pracovník letiska príde k vám s invalidným vozíkom — zostaňte na mieste.",
        "medical": "Pomoc je privolaná, lístok {id}. Pracovník letiska a prvá pomoc sú na ceste — "
                   "zostaňte na mieste, neodchádzajte.",
        "lost": "Pomoc je privolaná, lístok {id}. Pracovník letiska príde a odprevadí vás — "
                "zostaňte na mieste.",
        "child": "Lístok {id} je vytvorený a pomoc privolaná. Pracovníci letiska už dieťa hľadajú — "
                 "zostaňte blízko miesta, kde ste si všimli, že chýba.",
        "other": "Pomoc je privolaná, lístok {id}. Pracovník letiska príde k vám — zostaňte na mieste "
                 "a krátko povedzte, čo sa stalo.",
    },
}
ESCALATED_NOTE = {
    "ru": "Вы не ответили — заявка помечена как экстренная, помощь идёт без ответа.",
    "en": "You stopped answering — the ticket is marked as an emergency and help is on the way.",
    "sk": "Neodpovedali ste — lístok je označený ako núdzový a pomoc je na ceste.",
}

# --------------------------------------------------------------- message detection
# A child is not a problem on its own ("travelling with a child"), only a missing or alone one.
CHILD_WORDS = ("ребёнок", "ребенок", "ребёнк", "ребенк", "дети", "дитя", "малыш", "подросток",
               "child", "children", "kid", "toddler", "unaccompanied", "minor",
               "dieťa", "dieta", "deti", "bábätk", "babatk")
# "Мой сын пропал" names the child by relation, not by the word "ребёнок". The English forms keep
# the possessive so that "personal" or "person" never read as a missing son.
FAMILY_WORDS = ("сын", "доч", "внук", "внучк", "племянн", "племянниц",
                "my son", "my daughter", "our son", "our daughter", "his son", "her son",
                "his daughter", "her daughter", "their son", "their daughter",
                "syn", "dcér", "dcer", "vnuk", "vnučk", "vruck")
CHILD_TROUBLE_WORDS = ("потерял", "потеряш", "пропал", "пропала", "один", "одна",
                       "осталс", "убежал", "не могу найти", "не нашли", "ищу",
                       "alone", "lost", "missing", "went away", "ran off", "cannot find",
                       "can't find", "looking for",
                       "straten", "stratil", "sám", "sama", "sam", "zmizol", "neviem nájsť")
# A relative alone is not enough: "my son lost his bag" is a baggage question, so a family word
# needs the child itself to be gone, not just a general "lost" somewhere in the sentence.
FAMILY_TROUBLE_WORDS = ("пропал", "пропала", "потерялся", "потерялась", "потеряш", "не могу найти",
                        "не нашли", "ищу", "осталс", "убежал", "один", "одна",
                        "missing", "went away", "ran off", "cannot find", "can't find",
                        "looking for", "is gone", "alone", "is lost", "went missing",
                        "lost my son", "lost my daughter",
                        "stratil", "stratila", "zmizol", "zmizla", "neviem nájsť", "sám", "sama")
MEDICAL_WORDS = ("мне плохо", "плохо себя", "стало плохо", "тошнит", "обморок", "задыха",
                 "сердечн", "нездоров", "температур", "болит", "боль в", "кровотеч", "травм",
                 "врача", "скорую", "unwell", "feel sick", "i feel bad", "fainting", "passed out",
                 "chest pain", "injured", "bleeding", "cannot breathe", "can't breathe", "sick",
                 "nedobre", "mdlo", "nevolno", "bolí ma", "boli ma", "zranen", "krvác",
                 "zle mi je", "je mi zle", "zle sa cítim", "necitim sa dobre", "necítim sa dobre",
                 # A passenger cannot breathe, has fallen, or asks for an ambulance in so many
                 # words: those are emergencies even without the word "help".
                 "не могу дышать", "не дышу", "тяжело дышать", "трудно дышать", "задыхаюсь",
                 "не могу встать", "не могу поднят", "упал", "упала", "потерял сознание",
                 "потеряла сознание", "скорая", "неотложк", "аллерги", "нужен врач", "нужна врач",
                 "вызовите врач", "вызовите скор",
                 "difficulty breathing", "hard to breathe", "ambulance", "first aid", "allergic",
                 "need a doctor", "need a medic", "collapsed", "fell down", "i fell",
                 "nemôžem dýchať", "nemozem dychat", "záchranku", "zachranku", "lekára", "alergi")
WHEELCHAIR_WORDS = ("wheelchair", "wheel chair", "не могу идти", "cannot walk", "can't walk",
                    "немощ", "prm", "reduced mobility", "immobile")
# "коляска", "kočík", "stroller" mean a pram as often as a wheelchair: they only count together
# with a word that shows the passenger is asking for one ("travelling with a stroller" is not).
AMBIGUOUS_MOBILITY_WORDS = ("коляск", "колясоч", "vozík", "vozik", "kočík", "kocik", "stroller",
                            "pram", "костыл", "crutch")
NEED_WORDS = ("нужн", "надо", "требу", "привез", "вызови", "позови", "позовите",
              "need", "require", "bring", "call", "potreb", "privez", "zavolaj")
LOST_PERSON_WORDS = ("потерялся", "потерялась", "потерялись", "заблудил", "я потерял", "я потеряла",
                     "не могу найти выход", "не знаю где я", "не знаю, где я", "куда идти",
                     "i'm lost", "i am lost", "got lost", "where am i", "cannot find my way",
                     "can't find my way", "lost my way",
                     "stratený", "stratil som sa", "stratila som sa", "neviem kde som")
# Strong "call someone": the passenger is asking for a person, not for an explanation.
CALL_WORDS = ("на помощь", "позови", "позовите", "зови", "вызови", "вызовите", "спасите",
              "срочно помог", "mayday",
              "call help", "call for help", "call staff", "call security", "call someone",
              "help me", "send help", "get help", "emergency",
              "volaj", "zavolaj", "pomôžte mi", "pomozte mi", "privolaj", "tiesňov", "tiesnov",
              # A passenger who names the person they need is asking for help, not for a map.
              "сотрудник", "сотрудника", "работник аэропорт", "представител", "охрану", "полици",
              "a staff member", "staff member", "somebody", "someone", "security", "police",
              "zamestnanc", "pracovník", "pracovnika", "ochrank",
              # A theft is an emergency too: the passenger needs staff, not an explanation.
              "обокрал", "ограбил", "украл", "украли", "пропал кошел", "пропали документ",
              "robbed", "burgled", "stolen", "pickpocket",
              "okradl", "ukradl", "ukradli")
# Weak help words only start a ticket when the message is short and asks for nothing else:
# "помогите найти туалет" is a navigation question, not a distress call.
WEAK_CALL_WORDS = ("помоги", "помогите", "помощь", "help", "pomôž", "pomoz", "pomoc", "pomôžte",
                   "pomozte")
SERVICE_WORDS = ("туалет", "toilet", "wc", "аптек", "pharmac", "lekár", "lekar", "кафе", "cafe",
                 "кофе", "coffee", "поесть", "food", "ресторан", "restaurant", "магазин", "shop",
                 "банкомат", "atm", "обмен", "exchange", "такси", "taxi", "автобус", "bus",
                 "гейт", "gate", "brána", "brána", "регистрац", "check-in", "checkin", "багаж",
                 "baggage", "luggage", "batožin", "batozin", "розетк", "зарядк", "charger", "wifi",
                 "wi-fi", "вода", "water", "лифт", "lift", "elevator", "парковк", "parking")
SOS_TOKENS = ("сос", "sos", "mayday", "ау")
# "как вызвать помощь" asks how the service works; it is not a call for help.
QUESTION_START = re.compile(r"^\s*(как|где|куда|почему|чем|how|where|what|kde|ako|kedy|čo|co)\b",
                            re.IGNORECASE)
IMPERATIVE = re.compile(r"\b(помоги|помогите|позови|позовите|зови|сос|sos|help me|volaj|zavolaj|pomôž|pomoz)\b",
                        re.IGNORECASE)
# "я потерял багаж" is a service request, not an emergency: it goes to the Lost & Found counter.
LOST_BAGGAGE_WORDS = ("потерял багаж", "потеряла багаж", "потеряли багаж", "пропал багаж",
                      "пропала сумк", "пропал чемодан", "багаж не приш", "не пришёл багаж",
                      "не пришел багаж", "нет багажа", "потеря багажа", "чемодан не приш",
                      "потерял чемодан", "потеряла чемодан", "потерял сумк", "потеряла сумк",
                      "потерял рюкзак", "потеряла рюкзак", "забыл сумк", "забыла сумк",
                      "забыл чемодан", "забыла чемодан", "забыл рюкзак", "забыла рюкзак",
                      "оставил сумк", "оставила сумк", "сумка пропала", "чемодан пропал",
                      "lost my bag", "lost my bags", "lost my luggage", "lost baggage",
                      "lost luggage", "lost my backpack", "lost my suitcase", "lost my case",
                      "lost a bag", "bag is missing", "baggage did not arrive",
                      "baggage didn't arrive", "luggage did not arrive", "suitcase is missing",
                      "missing luggage", "missing bag", "baggage is missing", "delayed baggage",
                      "damaged baggage", "left my bag", "left my luggage", "left my suitcase",
                      "stratená batožina", "stratil som batožinu", "stratila som batožinu",
                      "batožina nedorazila", "batožina chýba", "stratil som tašku",
                      "nechal som tašku")
BAGGAGE_TOPIC_WORDS = ("багаж", "чемодан", "сумк", "рюкзак", "bag", "luggage", "baggage",
                       "suitcase", "backpack", "batožin", "batozin", "tašk", "task")


def lost_baggage(text: str) -> bool:
    """The passenger lost a bag: route them to the counter, do not open an emergency ticket."""
    return _has(text, LOST_BAGGAGE_WORDS)


def mentions_baggage(text: str) -> bool:
    return _has(text, BAGGAGE_TOPIC_WORDS)


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def _sos(text: str) -> bool:
    """Short distress tokens are matched as whole words: "сос" must not fire inside "сосед"."""
    words = re.findall(r"[a-zа-яё]+", text)
    if any(word in SOS_TOKENS for word in words):
        return True
    # A bare "help" is a call only when it is the point of the message, not "how can you help me".
    return "help" in words and (len(words) <= 6 or "me" in words or "us" in words)


def _weak_call(text: str) -> bool:
    """A weak "help me" counts only when nothing else is asked for: no service, no question."""
    if not _has(text, WEAK_CALL_WORDS):
        return False
    if _has(text, SERVICE_WORDS):
        return False
    return len(re.sub(r"[^\w\s]", " ", text).split()) <= 6


def _calls_for_help(text: str) -> bool:
    return _sos(text) or _has(text, CALL_WORDS) or _weak_call(text)


def detect_request(text: str) -> Optional[str]:
    """Category of help the passenger is asking for, or None when this is an ordinary question."""
    lowered = f" {(text or '').lower().strip()} "
    if len(lowered) < 3 or lost_baggage(lowered):
        return None
    if QUESTION_START.match(lowered) and not IMPERATIVE.search(lowered):
        return None          # "как вызвать помощь?" is a question about the service

    if (_has(lowered, CHILD_WORDS) and (_has(lowered, CHILD_TROUBLE_WORDS)
                                        or _calls_for_help(lowered))) or (
            _has(lowered, FAMILY_WORDS) and _has(lowered, FAMILY_TROUBLE_WORDS)):
        return "child"
    if _has(lowered, MEDICAL_WORDS):
        return "medical"
    if _has(lowered, WHEELCHAIR_WORDS):
        return "wheelchair"
    if _has(lowered, AMBIGUOUS_MOBILITY_WORDS) and _has(lowered, NEED_WORDS):
        return "wheelchair"
    if _has(lowered, LOST_PERSON_WORDS):
        return "lost"
    if _calls_for_help(lowered):
        return "other"
    return None


# ------------------------------------------------------------------------- delivery
def SEND(ticket: "HelpTicket", escalated: bool = False) -> None:
    """Where a ticket leaves the agent.

    Deliberately a stub for now: the staff screen, a pager or a messenger is connected here
    later. Until then nothing is transmitted, so the demo cannot page anyone by accident.
    """
    pass


# --------------------------------------------------------------------------- tickets
@dataclass
class HelpTicket:
    id: str
    category: str
    note: str
    conversation: str
    created_at: str
    status: str = "new"                 # new | escalated | done | cancelled
    language: str = "ru"
    source: str = "chat"                # chat | button
    place_id: Optional[str] = None
    floor_id: Optional[str] = None
    x: Optional[float] = None
    y: Optional[float] = None
    flight_id: Optional[str] = None
    updated_at: Optional[str] = None
    escalated_at: Optional[str] = None
    escalation_reason: Optional[str] = None
    escalation_announced: bool = False   # has the passenger been told about the escalation yet?
    last_activity_ts: float = 0.0       # internal, arithmetic only

    @property
    def title(self) -> str:
        return CATEGORIES.get(self.category, CATEGORIES["other"])[0]

    @property
    def staff_hint(self) -> str:
        return CATEGORIES.get(self.category, CATEGORIES["other"])[1]

    @property
    def is_open(self) -> bool:
        return self.status in OPEN

    @property
    def message(self) -> str:
        """What the passenger is told, in their own language."""
        template = CONFIRMATION.get(self.language, CONFIRMATION["ru"]).get(self.category)
        if template is None:
            template = CONFIRMATION["ru"]["other"]
        text = template.format(id=self.id)
        if self.status == "escalated":
            text += " " + ESCALATED_NOTE.get(self.language, ESCALATED_NOTE["ru"])
        return text

    def to_dict(self) -> dict[str, Any]:
        data = {key: value for key, value in vars(self).items() if key != "last_activity_ts"}
        return {**data, "category_title": self.title, "staff_hint": self.staff_hint,
                "open": self.is_open, "message": self.message}


class TicketDesk:
    """Tickets of one process, grouped by category — never ranked by how serious they sound.

    `send` is the delivery seam (SEND by default). `clock` returns an aware datetime so the
    silence rule can be tested without waiting two minutes.
    """

    def __init__(self, clock: Callable[[], datetime], send: Callable[..., None] = SEND,
                 silence_after_s: float = SILENCE_AFTER_S, dedup_s: float = DEDUP_S):
        self.clock, self.send = clock, send
        self.silence_after_s, self.dedup_s = silence_after_s, dedup_s
        self._items: dict[str, HelpTicket] = {}

    # ---------------------------------------------------------------- passenger
    def create(self, category: str, note: str = "", conversation: str = "", language: str = "ru",
               place_id: str | None = None, floor_id: str | None = None, x: float | None = None,
               y: float | None = None, flight_id: str | None = None) -> HelpTicket:
        if category not in CATEGORIES:
            raise ValueError(f"Unknown category '{category}'. Use one of: {', '.join(CATEGORIES)}")
        now = self.clock()
        same = self._recent(conversation, category, now)
        if same is not None:                     # "зови на помощь" twice is one passenger
            same.last_activity_ts = now.timestamp()
            return same
        stamp = now.isoformat(timespec="seconds")
        ticket = HelpTicket(id=uuid.uuid4().hex[:6].upper(), category=category,
                            note=(note or "").strip()[:500], conversation=conversation,
                            created_at=stamp, language=language if language in CONFIRMATION else "ru",
                            place_id=place_id, floor_id=floor_id, x=x, y=y, flight_id=flight_id,
                            last_activity_ts=now.timestamp())
        self._items[ticket.id] = ticket
        self.send(ticket)
        return ticket

    def get(self, ticket_id: str) -> HelpTicket | None:
        return self._items.get((ticket_id or "").upper())

    def open_for(self, conversation: str) -> list[HelpTicket]:
        return self.list([t for t in self._items.values() if t.conversation == conversation])

    def list(self, tickets: list[HelpTicket] | None = None,
             only_open: bool = True) -> list[HelpTicket]:
        """Grouped by category (button order), oldest first inside a group.

        There is no severity ranking: every category is equally important, so an order that
        pretends one ticket matters more than another would be wrong.
        """
        items = self._items.values() if tickets is None else tickets
        chosen = [t for t in items if not only_open or t.is_open]
        return sorted(chosen, key=lambda t: (CATEGORY_ORDER.index(t.category), t.created_at))

    # ------------------------------------------------------------------- staff
    def escalate(self, ticket_id: str, reason: str = "passenger_stopped_responding") -> HelpTicket:
        ticket = self.get(ticket_id)
        if ticket is None:
            raise KeyError(ticket_id)
        if not ticket.is_open:
            raise ValueError(f"Ticket {ticket.id} is already {ticket.status}")
        now = self.clock()
        stamp = now.isoformat(timespec="seconds")
        ticket.status, ticket.escalated_at = "escalated", stamp
        ticket.escalation_reason, ticket.updated_at = reason, stamp
        ticket.last_activity_ts = now.timestamp()
        self.send(ticket, escalated=True)
        return ticket

    def close(self, ticket_id: str, status: str = "done") -> HelpTicket:
        ticket = self.get(ticket_id)
        if ticket is None:
            raise KeyError(ticket_id)
        if not ticket.is_open:
            raise ValueError(f"Ticket {ticket.id} is already {ticket.status}")
        ticket.status = status
        ticket.updated_at = self.clock().isoformat(timespec="seconds")
        return ticket

    # --------------------------------------------------------------- silence
    def touch(self, conversation: str) -> None:
        """The passenger is still answering, so their open tickets are not silent (yet)."""
        now = self.clock().timestamp()
        for ticket in self._items.values():
            if ticket.conversation == conversation and ticket.is_open:
                ticket.last_activity_ts = now

    def sweep(self) -> list[HelpTicket]:
        """Escalate calls for help that nobody answered. Called on every chat message.

        A full deployment also wants a timer that calls this, so a passenger who closes the app
        is still helped; the agent itself only sees requests.
        """
        now = self.clock().timestamp()
        raised: list[HelpTicket] = []
        for ticket in self.list(only_open=False):
            if ticket.status != "new":
                continue
            if now - ticket.last_activity_ts >= self.silence_after_s:
                raised.append(self.escalate(ticket.id))
        return raised

    def unannounced_escalations(self, conversation: str) -> list[HelpTicket]:
        """Escalated tickets of this conversation the passenger has not been told about.

        The sweep runs on whoever writes next, which may be a different passenger, so the
        owner of the ticket must be told the next time they show up themselves.
        """
        return [t for t in self.list(only_open=True)
                if t.conversation == conversation and t.status == "escalated"
                and not t.escalation_announced]

    def mark_announced(self, tickets: list[HelpTicket]) -> None:
        for ticket in tickets:
            ticket.escalation_announced = True

    # --------------------------------------------------------------- helpers
    def _recent(self, conversation: str, category: str, now: datetime) -> HelpTicket | None:
        for ticket in self._items.values():
            if (ticket.is_open and ticket.conversation == conversation
                    and ticket.category == category
                    and now.timestamp() - ticket.last_activity_ts < self.dedup_s):
                return ticket
        return None


def categories() -> list[dict[str, Any]]:
    """The button set the chat and the app share: five reasons, all equally important."""
    return [{"id": key, "title": title, "hint": hint} for key, (title, hint) in CATEGORIES.items()]
