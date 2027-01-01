import time

import pytest

from app.core.db import Problem
from app.core.domain import Bot
from app.modules.trading.evaluator import bounded


def endless():
    while True:
        time.sleep(0.2)


def test_bot_timeout():
    with pytest.raises(Problem):
        bounded(timeout=0.2, evaluate=endless)
    bot = Bot(name="other", budget=100, stop=".1", strategy="trend", group="safe", symbol="BTCUSDT")
    assert bounded(bot, [{"close": v} for v in range(81, 101)], timeout=5)[0] == 1
