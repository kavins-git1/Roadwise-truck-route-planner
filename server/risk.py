from enum import IntEnum
from math import isfinite


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


BUCKETS = ("low", "moderate", "high", "severe", "no_travel", "unknown")


def _usable(value):
    return isinstance(value, (float, int)) and isfinite(value) and value >= 0


def assess(wind, rain, snow, load):
    """Return the overall risk and the condition(s) responsible for it."""
    readings = {}
    wind_rule = None
    if _usable(wind):
        level = Risk(sum(wind >= bound for bound in (25, 35, 45, 55)))
        if level == Risk.SEVERE and load > 30_000:
            level, wind_rule = Risk.NO_TRAVEL, "Wind with load over 30,000 lb"
        elif level == Risk.HIGH and load > 40_000:
            level, wind_rule = Risk.SEVERE, "Wind with load over 40,000 lb"
        readings[wind_rule or "Wind"] = level
    if _usable(rain):
        readings["Rain"] = Risk(sum(rain >= bound for bound in (.10, .25, .50)) + (rain > 1))
    if _usable(snow):
        readings["Snow"] = Risk(sum(snow >= bound for bound in (.5, 1, 2)) + (snow > 3))

    highest = max(readings.values(), default=Risk.LOW)
    if len(readings) < 3 and highest != Risk.NO_TRAVEL:
        return None, ["Incomplete forecast"]
    return int(highest), [condition for condition, level in readings.items() if level == highest]


def summarize(checkpoints):
    """Assign each checkpoint the stretch from midpoint to midpoint."""
    miles = dict.fromkeys(BUCKETS, 0.0)
    weighted = 0.0
    for index, point in enumerate(checkpoints):
        mile = point["mile"]
        start = (checkpoints[index - 1]["mile"] + mile) / 2 if index else 0
        end = (checkpoints[index + 1]["mile"] + mile) / 2 if index + 1 < len(checkpoints) else mile
        risk = point["risk"]
        width = end - start
        miles[BUCKETS[risk] if risk is not None else "unknown"] += width
        if risk is not None:
            weighted += width * risk
    known = sum(miles[bucket] for bucket in BUCKETS[:-1])
    return miles, weighted / known if known > 0 else None


def recommend(routes):
    eligible = [
        route for route in routes
        if route["risk_miles"]["no_travel"] == 0
        and route["risk_miles"]["unknown"] == 0
        and route["average_risk"] is not None
    ]
    if not eligible:
        return None
    return min(eligible, key=lambda route: (
        round(route["risk_miles"]["severe"], 8),
        round(route["risk_miles"]["high"], 8),
        round(route["average_risk"], 8),
        route["duration_seconds"],
    ))["id"]
