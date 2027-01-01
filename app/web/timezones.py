"""User preferences affect presentation only. Trading and reporting stay on UTC."""

from datetime import datetime
from functools import cache
from zoneinfo import ZoneInfo, available_timezones


@cache
def zones():
    available = available_timezones()
    first = ["UTC", "Europe/Zurich"]
    return first + sorted(
        z for z in available if "/" in z and z not in first and not z.startswith(("posix/", "right/"))
    )


def local_time(value, zone, fmt="%d.%m.%Y %H:%M:%S"):
    if not value:
        return "–"
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.astimezone(ZoneInfo(zone)).strftime(fmt)
