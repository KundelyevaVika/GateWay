"""Repositories: the only classes that read or write files in data/."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from gateway.models import Flight, Floor, InfoTopic, Place, Source


class JsonFile:
    """Small helper for reading and atomically writing one JSON file."""

    def __init__(self, path: Path):
        self.path = path

    def exists(self) -> bool:
        return self.path.is_file()

    def read(self) -> Any:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def write(self, data: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)


class MapRepository:
    """Terminal plan: floors, places and the walking graph."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.airport: dict[str, Any] = JsonFile(data_dir / "airport.json").read()
        self.graph: dict[str, Any] = JsonFile(data_dir / "graph.json").read()
        raw_places = JsonFile(data_dir / "places.json").read()["places"]
        self.places: list[Place] = [Place.from_dict(p) for p in raw_places]
        self.floors: list[Floor] = [
            Floor(id=f["id"], name=f["name"], level_index=f["level_index"],
                  image=f["image"], width_px=f["width_px"], height_px=f["height_px"])
            for f in self.airport["floors"]
        ]

    def map_source(self) -> Source:
        src = self.airport["source"]
        return Source(id=src["id"], title="Bratislava Airport terminal map (2018, digitised by the team)",
                      url=None, checked=self.airport.get("created_at"))

    def floor_image_path(self, floor_id: str) -> Path | None:
        for floor in self.floors:
            if floor.id == floor_id:
                return self.data_dir / floor.image
        return None


class FlightRepository:
    """flights.json produced by gateway.ingest.FlightUpdater."""

    def __init__(self, path: Path):
        self.file = JsonFile(path)

    def exists(self) -> bool:
        return self.file.exists()

    def load_document(self) -> dict[str, Any]:
        if not self.file.exists():
            return {"generated_at": None, "source": None, "flights": []}
        return self.file.read()

    def load(self) -> list[Flight]:
        return [Flight.from_dict(f) for f in self.load_document().get("flights", [])]

    def save_document(self, document: dict[str, Any]) -> None:
        self.file.write(document)


class InfoRepository:
    """Rules and practical information with their sources (data/info.json)."""

    def __init__(self, path: Path):
        raw = JsonFile(path).read()
        self.sources: list[Source] = [Source(**s) for s in raw["sources"]]
        self.topics: list[InfoTopic] = [
            InfoTopic(id=t["id"], title=t["title"], text=t["text"],
                      keywords=tuple(t.get("keywords", ())), source_ids=tuple(t["source_ids"]))
            for t in raw["topics"]
        ]
