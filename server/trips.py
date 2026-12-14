from datetime import UTC, timedelta

from .demo import DESTINATION, ORIGIN, demo_routes, demo_weather
from .geometry import at_mile, checkpoint_miles, segment
from .providers import forecast_at, geocode, point_key, truck_routes, weather_series
from .risk import assess, recommend, summarize

FORECAST_HOURS = 48
MIN_DEPARTURE_GRACE = timedelta(minutes=10)
MAX_DEPARTURE = timedelta(days=7)
MAX_ROUTE_MILES = 3_000


def iso(moment):
    return moment.astimezone(UTC).isoformat(timespec="seconds")


def plan_trip(origin, destination, departure, load, spacing, now, demo=False):
    start = now.replace(minute=0, second=0, microsecond=0)
    if demo:
        origin, destination = ORIGIN, DESTINATION
        named_routes = demo_routes()
    else:
        origin, destination = geocode(origin), geocode(destination)
        if (origin["lat"], origin["lon"]) == (destination["lat"], destination["lon"]):
            raise ValueError("Choose a different origin and destination.")
        live_routes = truck_routes(origin, destination)
        named_routes = [(f"Route {index}", route) for index, route in enumerate(live_routes, 1)]
    if not named_routes:
        raise ValueError("The provider returned no usable routes.")
    if max(route.miles[-1] for _, route in named_routes) > MAX_ROUTE_MILES:
        raise ValueError("The longest option exceeds 3,000 miles. Plan this trip in shorter legs.")

    measures = [
        (name, route, [(mile, *at_mile(route, mile)[:2]) for mile in checkpoint_miles(route.miles[-1], spacing)])
        for name, route in named_routes
    ]
    latest = departure + timedelta(seconds=max(route.seconds[-1] for _, route in named_routes))
    horizon = max(start + timedelta(hours=FORECAST_HOURS), latest) + timedelta(hours=1)
    series = {} if demo else weather_series(
        (point for _, _, points in measures for _, point, _ in points), start - timedelta(hours=1), horizon,
    )

    def weather(point, time):
        if demo:
            return demo_weather(point, (time - start).total_seconds() / 3600)
        return forecast_at(series.get(point_key(point), {}), time)

    frames = [start + timedelta(hours=hour) for hour in range(FORECAST_HOURS + 1)]
    routes = []
    for index, (name, route, points) in enumerate(measures, 1):
        checkpoints = []
        for point_index, (mile, point, elapsed) in enumerate(points):
            eta = departure + timedelta(seconds=elapsed)
            wind, rain, snow = weather(point, eta)
            risk, factors = assess(wind, rain, snow, load)
            checkpoints.append({
                "id": point_index,
                "mile": mile,
                "position": point,
                "eta": iso(eta),
                "risk": risk,
                "factors": factors,
                "wind": wind,
                "rain": rain,
                "snow": snow,
                "forecast": [assess(*weather(point, time), load)[0] for time in frames],
            })

        bounds = [0] + [(a[0] + b[0]) / 2 for a, b in zip(points, points[1:])] + [route.miles[-1]]
        segments = [segment(route, a, b) for a, b in zip(bounds, bounds[1:])]
        miles, average = summarize(checkpoints)
        routes.append({
            "id": str(index), "name": name, "miles": route.miles[-1],
            "duration_seconds": route.seconds[-1],
            "arrival": iso(departure + timedelta(seconds=route.seconds[-1])),
            "coordinates": route.coordinates, "segments": segments, "checkpoints": checkpoints,
            "risk_miles": miles, "average_risk": average,
        })

    return {
        "mode": "demo" if demo else "live",
        "origin": origin, "destination": destination,
        "departure": iso(departure), "load": load, "spacing": spacing,
        "forecast_start": iso(start), "forecast_hours": FORECAST_HOURS,
        "routes": routes, "recommended": recommend(routes),
    }
