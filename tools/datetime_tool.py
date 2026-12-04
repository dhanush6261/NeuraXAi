"""Deterministic local date and time tools."""
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_CITIES = {"london": "Europe/London", "hyderabad": "Asia/Kolkata", "delhi": "Asia/Kolkata", "new york": "America/New_York", "tokyo": "Asia/Tokyo"}

def current_date(): return datetime.now().date().isoformat()
def current_time(city=None):
    try:
        zone = ZoneInfo(_CITIES[city.lower()]) if city else datetime.now().astimezone().tzinfo
    except (KeyError, ZoneInfoNotFoundError, AttributeError):
        raise ValueError(f"I don't know the time zone for {city}.")
    return datetime.now(zone).strftime("%H:%M")
