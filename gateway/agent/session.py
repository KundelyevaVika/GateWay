"""Conversation memory for the assistant.

`/api/chat` keeps the agreed request shape ({message, context}), so the browser cannot send the
dialogue history. The agent therefore remembers it itself: after every answer it stores the
question and the reply, and the next question is planned and answered with those turns.

If the route layer ever forwards an explicit `history`, that wins and the memory is not used.
Turns live only in this process: a restart starts a new conversation.
"""
from __future__ import annotations

import time
from collections import deque
from typing import Any

MAX_HISTORY_TURNS = 6          # the PDF asks for the last 4-6 replies
MAX_HISTORY_CHARS = 1000       # one turn, so a pasted wall of text cannot eat the context window
IDLE_RESET_S = 30 * 60         # a conversation older than this starts fresh
DEFAULT_KEY = ""               # the single shared conversation of a demo session

# The browser does not send an identity today; read one if a client ever adds it to `context`.
KEY_FIELDS = ("session_id", "conversation_id", "chat_id", "client_id")


def conversation_key(context: dict[str, Any] | None) -> str:
    """Who is talking. Falls back to one shared conversation, which is what the app needs now."""
    for field in KEY_FIELDS:
        value = (context or {}).get(field)
        if isinstance(value, (str, int)) and str(value).strip():
            return str(value).strip()[:100]
    return DEFAULT_KEY


class ConversationMemory:
    """Last few turns per conversation, with an idle reset so old chats do not leak into new ones."""

    def __init__(self, max_turns: int = MAX_HISTORY_TURNS, idle_reset_s: float = IDLE_RESET_S,
                 clock=time.monotonic):
        self.max_turns, self.idle_reset_s, self.clock = max_turns, idle_reset_s, clock
        self._turns: dict[str, deque[dict[str, str]]] = {}
        self._seen: dict[str, float] = {}

    def turns(self, key: str = DEFAULT_KEY) -> list[dict[str, str]]:
        """Copy of the stored turns; empty after an idle reset."""
        if self._seen and self.clock() - self._seen.get(key, 0.0) > self.idle_reset_s:
            self.reset(key)
        return [dict(turn) for turn in self._turns.get(key, ())]

    def remember(self, key: str, question: str, answer: str) -> None:
        stored = self._turns.setdefault(key, deque(maxlen=self.max_turns * 2))
        for role, text in (("user", question), ("assistant", answer)):
            text = (text or "").strip()[:MAX_HISTORY_CHARS]
            if text:
                stored.append({"role": role, "text": text})
        self._seen[key] = self.clock()

    def reset(self, key: str = DEFAULT_KEY) -> None:
        self._turns.pop(key, None)
        self._seen.pop(key, None)
