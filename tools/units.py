"""Small, explicit unit conversion tool."""
_UNITS = {("km", "miles"): 0.621371, ("miles", "km"): 1 / 0.621371, ("kg", "lb"): 2.20462, ("lb", "kg"): 1 / 2.20462}
def convert(value, source, target):
    key = (source.lower(), target.lower())
    if key not in _UNITS: raise ValueError(f"I can't convert {source} to {target}.")
    result = value * _UNITS[key]
    return round(result, 6)
