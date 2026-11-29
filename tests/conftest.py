import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from gateway.agent.llm import LLMClient
from gateway.api.container import Container
from gateway.config import PROJECT_ROOT, Settings

TZ = ZoneInfo("Europe/Bratislava")


class ScriptedLLM(LLMClient):
    """Replays prepared model replies and records what it was sent."""
    name = "scripted"

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    async def complete(self, system, messages):
        self.calls.append(messages)
        return self.replies.pop(0)


@pytest.fixture()
def settings(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(PROJECT_ROOT / "data", data, ignore=shutil.ignore_patterns("flights.json", "help_requests.json"))
    # The terminal map and the recorded sample in data/ are Bratislava's, so tests run on LZIB.
    return Settings(data_dir=data, airport="LZIB", refresh_flights_on_start=False,
                    opensky_credentials=tmp_path / "missing-credentials.json")


def afternoon() -> datetime:
    """Tests run at a fixed 16:00 so flight statuses do not depend on when pytest is run."""
    return datetime.now(TZ).replace(hour=16, minute=0, second=0, microsecond=0)


@pytest.fixture()
def container(settings):
    c = Container(settings, llm=ScriptedLLM([]), clock=afternoon)
    c.flight_updater.update("sample")
    return c


@pytest.fixture()
def fixed_now():
    return datetime(2026, 11, 28, 16, 0, tzinfo=TZ)
