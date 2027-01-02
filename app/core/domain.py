from decimal import ROUND_CEILING, ROUND_FLOOR
from decimal import Decimal as D
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.db import dec, require
from app.core.intervals import Frame

TEMPLATES = {
    "trend": "Trendfolge",
    "mean": "Mean Reversion",
    "momentum": "Momentum",
    "breakout": "Breakout",
    "grid": "Grid",
    "dca": "DCA",
    "event": "Ereignisfilter",
    "vol": "Volatilitätssteuerung",
    "balance": "Rebalancing",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Params(Strict):
    fast: int = Field(default=5, ge=1, le=499)
    window: int = Field(default=20, ge=2, le=500)
    entry: D = Field(default=D(".02"), gt=0)
    exit: D = Field(default=D("0"), ge=0)
    volatility: D = Field(default=D(".2"), gt=0)
    duration: int = Field(default=48, gt=0)
    volume: D = Field(default=D(1), ge=0)
    spread: D = Field(default=D(".005"), ge=0, lt=1)
    low: D = Field(default=D(80), gt=0)
    high: D = Field(default=D(120), gt=0)
    levels: int = Field(default=5, ge=2, le=100)
    cadence: int = Field(default=1, gt=0)
    amount: D = Field(default=D(20), gt=0)
    cost: D = Field(default=D(1), ge=0)
    weight: D = Field(default=D(".5"), ge=0, le=1)
    band: D = Field(default=D(".05"), ge=0, le=1)
    minimum: D = Field(default=D(5), ge=0)
    scale: D = Field(default=D(1), gt=0, le=1)
    quality: D = Field(default=D(".7"), ge=0, le=1)
    category: str = "Krypto"

    @model_validator(mode="after")
    def validate_bounds(self):
        require(
            self.fast < self.window and self.low < self.high and self.exit < self.entry,
            "Ungültige Fenster, Grenzen oder Schwellen",
        )
        return self


class Bot(Strict):
    name: str = Field(min_length=1, max_length=80)
    strategy: str
    revision: str = Field(default="v1", min_length=1)
    profile: Literal["RULES", "REVIEW", "LAB"] = "RULES"
    time_in_force: Literal["GTC", "IOC", "FOK"] = "GTC"
    group: str = Field(min_length=1)
    symbol: str = Field(pattern=r"^[A-Z0-9]{2,12}USDT$")
    frame: Frame = "15m"
    budget: D = Field(gt=0, le=10**16)
    priority: int = Field(default=1, ge=0, le=100)
    stop: D = Field(gt=0, lt=1)
    params: Params = Field(default_factory=Params)

    @model_validator(mode="after")
    def valid(self):
        require(
            self.strategy in TEMPLATES and (self.strategy != "event" or self.profile != "RULES"),
            "Strategie für dieses Profil gesperrt",
        )
        return self


class Group(Strict):
    name: str = Field(min_length=1)
    weight: D = Field(ge=0, le=1)
    limit: D = Field(ge=0)
    factor: D = Field(default=D(1), ge=0, le=1)
    positions: int = Field(gt=0)
    asset: D = Field(gt=0)
    risk: D = Field(gt=0)
    loss: D = Field(gt=0)
    drawdown: D = Field(gt=0, le=1)
    turnover: D = Field(gt=0)
    cooldown: int = Field(ge=0)
    phase_factors: dict[str, D] = Field(default_factory=dict)

    @model_validator(mode="after")
    def factors(self):
        require(
            all(
                k in {"VOLATILE", "ILLIQUID", "UNKNOWN", "NORMAL", "TREND"} and 0 <= v <= 1
                for k, v in self.phase_factors.items()
            ),
            "Ungültige Phasenfaktoren",
        )
        return self

    symbols: list[str] = Field(min_length=1)
    strategies: list[str] = Field(min_length=1)


def floor(x, step, up=False):
    require(step > 0, "Ungültiges Raster")
    return (x / step).to_integral_value(rounding=ROUND_CEILING if up else ROUND_FLOOR) * step


def capacity(e, c, r, x, o, f, i, p):
    b = max(D(0), min(c, e - r))
    return b, max(D(0), min(b - x - o, f - r - i - p))


def group_limit(b, g):
    return min(g.limit, b * g.weight * g.factor)


def size(loss, distance, cost):
    require(distance > 0 and cost >= 0, "Ungültiger Ausstieg")
    return loss / (distance + cost)


def allocate(requests, budget, step):
    # (id, priority, amount)
    out = {i: D(0) for i, _, _ in requests}
    for level in sorted({p for _, p, _ in requests}):
        rows = sorted((i, floor(q, step)) for i, p, q in requests if p == level and q > 0)
        total = sum(q for i, q in rows)
        if total <= 0:
            continue
        amount = min(total, budget)
        for i, q in rows:
            out[i] = min(q, floor(q * amount / total, step))
            budget -= out[i]
        for i, q in rows:
            if budget >= step and out[i] + step <= q:
                out[i] += step
                budget -= step
    return out


def target(bot, bars, held=D(0), age=0, signal=None):
    p = bot.params
    k = bot.strategy
    data = [v for v in bars if v.get("closed", True)]
    n = p.window + int(k in ("momentum", "breakout"))
    if len(data) < n:
        return held, "WARMING_UP"
    last = data[-1]
    prices = [dec(v["close"]) for v in data[-n:]]
    require(min(prices) > 0, "Fehlender Referenzkurs")
    price = prices[-1]
    avg = sum(prices[-p.window :]) / p.window
    sd = (sum((v - avg) ** 2 for v in prices[-p.window :]) / p.window).sqrt()
    full = bot.budget / price
    goal = held
    if k == "trend":
        goal = full if sum(prices[-p.fast :]) / p.fast > avg and sd / avg <= p.volatility else D(0)
    elif k == "mean":
        if not sd:
            return held, "ZERO_VARIANCE"
        z = (price - avg) / sd
        if age >= p.duration or z >= -p.exit:
            goal = D(0)
        elif z <= -p.entry:
            goal = full
    elif k == "momentum":
        move = price / prices[0] - 1
        if move >= p.entry:
            goal = full
        elif move <= p.exit:
            goal = D(0)
    elif k == "breakout":
        prev = data[-n:-1]
        if (
            price > max(dec(v.get("high", v["close"])) for v in prev)
            and dec(last.get("volume", 0)) >= p.volume
            and dec(last.get("spread", 0)) <= p.spread
        ):
            goal = full
        elif price < min(dec(v.get("low", v["close"])) for v in prev):
            goal = D(0)
    elif k == "grid":
        goal = (
            full * floor((p.high - price) * p.levels / (p.high - p.low), D(1)) / p.levels
            if p.low <= price <= p.high
            else D(0)
        )
    elif k == "dca":
        if age < p.duration and age % p.cadence == 0 and dec(last.get("cost", 0)) <= p.cost:
            goal = min(full, held + p.amount / price)
    elif k == "event":
        if (
            signal
            and signal["category"] == p.category
            and signal["valid"]
            and dec(signal["quality"]) >= p.quality
        ):
            goal = full if signal["direction"] == "UP" else D(0)
    elif k == "vol":
        goal = full * min(p.scale, p.volatility * avg / sd) if sd else D(0)
    elif k == "balance":
        if (
            not age % p.cadence
            and abs(held / full - p.weight) > p.band
            and abs(full * p.weight - held) * price >= p.minimum
        ):
            goal = full * p.weight
    return goal, "BUY" if goal > held else "SELL" if goal < held else "HOLD"


def performance(points):
    # (value after flow, signed flow)
    start = None
    prev = D(0)
    index = None
    peak = dd = D(0)
    flows = D(0)
    for value, flow in points:
        if value is None:
            return dict(net=None, twr=None, drawdown=None)
        flows += flow
        if start is None:
            start = value - flow
        if index is None and value > 0:
            index = peak = D(100)
            dd = D(0)
        elif index is not None:
            index *= (value - flow) / prev
            peak = max(peak, index)
            dd = max(dd, 1 - index / peak)
        prev = value
        if value <= 0:
            index = None
    return dict(
        net=value - start - flows if start is not None else None,
        twr=index / 100 - 1 if index is not None else None,
        drawdown=dd,
    )


def regime(bars, previous, minimum, enter, leave):
    if len(bars) < minimum + 1:
        return "UNKNOWN"
    ratios = [dec(b["close"]) / dec(a["close"]) - 1 for a, b in zip(bars[-minimum - 1 :], bars[-minimum:])]
    if any(dec(b.get("volume", 1)) <= 0 for b in bars[-minimum:]):
        return "ILLIQUID"
    if all(abs(r) >= enter for r in ratios):
        return "VOLATILE" if min(ratios) < 0 else "TREND"
    return "NORMAL" if all(abs(r) <= leave for r in ratios) else previous
