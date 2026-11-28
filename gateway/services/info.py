"""Practical information (rules, transport, passenger rights) and the catalogue of sources."""
from __future__ import annotations

from gateway.models import InfoTopic, Source
from gateway.repositories import InfoRepository

OPENSKY_SOURCE = Source(
    id="opensky",
    title="OpenSky Network: flight movements at LZIB (gates, statuses and boarding times are simulated)",
    url="https://opensky-network.org",
)


class InfoService:
    def __init__(self, repo: InfoRepository):
        self._topics = {t.id: t for t in repo.topics}

    def all(self) -> list[InfoTopic]:
        return list(self._topics.values())

    def ids(self) -> list[str]:
        return list(self._topics)

    def get(self, topic_id: str) -> InfoTopic | None:
        return self._topics.get(topic_id)

    def search(self, text: str) -> list[InfoTopic]:
        text = text.lower()
        scored = [(sum(k.lower() in text for k in t.keywords), t) for t in self._topics.values()]
        return [t for score, t in sorted(scored, key=lambda s: -s[0]) if score > 0]


class SourceCatalog:
    """Resolves source ids from any tool result into title + link + check date."""

    def __init__(self, sources: list[Source]):
        self._sources = {s.id: s for s in sources}

    def resolve(self, ids: list[str]) -> list[dict]:
        return [self._sources[i].to_dict() if i in self._sources else {"id": i, "title": i, "url": None, "checked": None}
                for i in dict.fromkeys(ids)]
