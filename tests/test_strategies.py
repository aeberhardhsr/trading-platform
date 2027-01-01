from decimal import Decimal as D

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from app.core.db import Problem
from app.core.domain import Bot, allocate, performance, regime, target
from app.modules.research.research import windows


@pytest.mark.parametrize(
    "strategy,invalid",
    [
        ("trend", {"fast": 20}),
        ("mean", {"entry": 0}),
        ("momentum", {"window": 1}),
        ("breakout", {"volume": -1}),
        ("grid", {"low": 150}),
        ("dca", {"cadence": 0}),
        ("event", {"quality": 2}),
        ("vol", {"scale": 2}),
        ("balance", {"weight": 2}),
    ],
)
def test_templates(strategy, invalid):
    fields = dict(
        name="Test", strategy=strategy, profile="LAB", group="safe", symbol="BTCUSDT", budget=1000, stop=".05"
    )
    with pytest.raises((ValidationError, Problem)):
        Bot(**fields, params=invalid)
    bot = Bot(**fields)

    def run(values, **flags):
        return target(bot, [dict(close=v, volume=5) for v in values], **flags)[0]

    up = list(range(80, 101))
    flat = [100] * 21
    down = up[::-1]
    buy = down if strategy == "mean" else up
    data = dict(category="Krypto", quality=1, direction="UP", valid=True)
    assert run(buy, signal=data) > 0
    assert run(flat[:19]) == 0
    assert target(bot, [{"close": x} for x in flat[:19]] + [dict(close=120, closed=False)])[1] == "WARMING_UP"
    if strategy == "mean":
        assert run(up) == run(flat) == 0 and run(down, age=48) == 0
    if strategy == "momentum":
        assert run(down) == 0 and run(up[1:]) == 0
    if strategy == "trend":
        assert run(down) == run(flat) == 0
    if strategy == "breakout":
        assert run(down) == run(flat) == 0 and run(flat[:-1] + [101]) > 0
    if strategy == "grid":
        assert run([121] * 21) == 0 and run([80] * 21) == D("12.5")
    if strategy == "dca":
        assert run(flat, age=48) == 0 and run(flat, age=20) == D(".2")
    if strategy == "event":
        assert run(up, signal=dict(data, valid=False)) == run(up, signal=dict(data, direction="DOWN")) == 0
    if strategy == "vol":
        assert run(flat) == 0 and run(up) <= 10
    if strategy == "balance":
        assert run(flat, held=D("5")) == 5 and run(flat, held=D("10")) == 5


@given(st.lists(st.integers(0, 100), min_size=1, max_size=30), st.integers(0, 2000))
def test_allocation(amounts, budget):
    r = [(str(i), i % 3, D(q)) for i, q in enumerate(amounts)]
    out = allocate(r, D(budget), D(1))
    assert out == allocate(r[::-1], D(budget), D(1))
    assert all(0 <= out[i] <= q for i, p, q in r) and sum(out.values()) == min(budget, sum(amounts))


def test_windows():
    assert performance([])["net"] is None
    assert performance([(D(0), 0)])["twr"] is None
    assert performance([(D(100), 0), (D(80), 0)])["drawdown"] == D(".2")
    with pytest.raises(Problem):
        windows([(1, 3), (2, 5), (6, 8)])
    assert regime([dict(close=x) for x in [100, 100, 101, 120]], "NORMAL", 3, D(".05"), D(".01")) == "NORMAL"
