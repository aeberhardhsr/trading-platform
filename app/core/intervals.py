"""Binance Spot klines. All stored timestamps denote the opening instant in UTC."""

from datetime import datetime, timedelta, timezone
from typing import Literal, get_args

from app.core.db import require

Frame = Literal[
    "1s", "1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M"
]
FRAMES = get_args(Frame)
_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
_STEPS = {f: timedelta(seconds=int(f[:-1]) * _UNITS[f[-1]]) for f in FRAMES if f != "1M"}


def close_time(opened: datetime, frame: str) -> datetime:
    """Exclusive end of the candle, also the next expected opening instant."""
    require(frame in FRAMES, "Unbekannter Kerzenzeitrahmen")
    start = opened.astimezone(timezone.utc)
    if frame == "1M":
        return datetime(start.year + start.month // 12, start.month % 12 + 1, 1, tzinfo=timezone.utc)
    return start + _STEPS[frame]
