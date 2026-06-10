# -*- coding: utf-8 -*-
"""Slot computation for Nails Keta — pure functions, no I/O.

A start time T is bookable for `duration` minutes on a day iff:
  - the salon is open that weekday and [T, T+duration) fits in the hours
  - [T, T+duration) overlaps no existing interval (bookings + busy blocks)
  - if the day is today, T >= now + LEAD_MIN
"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Tirane")
SLOT_STEP = 30          # minutes between offered start times (keeps a natural buffer)
LEAD_MIN = 15           # same-day bookings need at least this much notice
HORIZON_DAYS = 60       # bookable window from today (~2 months; not mock data)


def now_local() -> datetime:
    return datetime.now(TZ)


def today_local() -> date:
    return now_local().date()


def round_up_to_step(minutes: int) -> int:
    return ((minutes + SLOT_STEP - 1) // SLOT_STEP) * SLOT_STEP


def hours_for(working_hours: dict, day: date):
    """Return (open_min, close_min) or None if closed. Keys are '0'=Mon..'6'=Sun."""
    entry = working_hours.get(str(day.weekday()))
    if not entry:
        return None
    return int(entry["open"]), int(entry["close"])


def overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


def slots_for_day(day: date, duration: int, working_hours: dict,
                  busy: list[tuple[int, int]], now: datetime | None = None) -> list[int]:
    """All bookable start minutes for `day`, given existing busy intervals."""
    wh = hours_for(working_hours, day)
    if wh is None:
        return []
    open_min, close_min = wh
    now = now or now_local()
    earliest = open_min
    if day == now.date():
        lead = now.hour * 60 + now.minute + LEAD_MIN
        earliest = max(earliest, lead)
    elif day < now.date():
        return []
    if day > now.date() + timedelta(days=HORIZON_DAYS):
        return []
    slots = []
    start = ((earliest + SLOT_STEP - 1) // SLOT_STEP) * SLOT_STEP
    while start + duration <= close_min:
        if not any(overlaps(start, start + duration, b0, b1) for b0, b1 in busy):
            slots.append(start)
        start += SLOT_STEP
    return slots


def fmt_min(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"
