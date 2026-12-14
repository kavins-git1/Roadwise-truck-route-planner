import json
import os
from concurrent.futures import ThreadPoolExecutor
from math import cos, radians
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache

from .geometry import at_mile, decode_polyline, distance, make_route

GEOCODER_URL = os.getenv("GEOCODER_URL", "https://geocoding-api.open-meteo.com/v1/search")
ROUTING_URL = os.getenv("VALHALLA_URL", "https://valhalla1.openstreetmap.de/route")
WEATHER_URL = os.getenv("WEATHER_URL", "https://api.open-meteo.com/v1/forecast")
VARIABLES = ("wind_speed_10m", "rain", "showers", "snowfall")
US_STATES = dict(zip(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
    "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming".split("|"),
))


class ProviderError(Exception):
    pass


class PlaceNotFound(Exception):
    pass


def get_json(url, params):
    separator = "&" if "?" in url else "?"
    request = Request(
        url + separator + urlencode(params),
        headers={"User-Agent": "RoadwiseAssessment/1.0", "Accept": "application/json"},
    )
    with urlopen(request, timeout=12) as response:
        return json.load(response)


def geocode(query):
    parts = [part.strip() for part in query.split(",")]
    if len(parts) == 2:
        try:
            lat, lon = map(float, parts)
        except ValueError:
            pass
        else:
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise PlaceNotFound("Coordinates are out of range.")
            return {"name": f"{lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon}

    cache_key = "geocode:" + query.casefold().replace(" ", "_")
    if (saved := cache.get(cache_key)) is not None:
        return saved
    try:
        data = get_json(GEOCODER_URL, {"name": parts[0], "count": 35, "language": "en"})
    except (OSError, ValueError) as error:
        raise ProviderError("The place search is unavailable. You can enter latitude, longitude directly.") from error
    for candidate in data.get("results", ()):
        region = candidate.get("admin1", "")
        country = candidate.get("country", "")
        qualifiers = {region.casefold(), country.casefold(), candidate.get("country_code", "").casefold()}
        matches = all(
            part.casefold() in qualifiers
            or (candidate.get("country_code") == "US" and US_STATES.get(part.upper()) == region)
            for part in parts[1:]
        )
        if matches:
            place = {
                "name": ", ".join(dict.fromkeys(filter(None, (candidate["name"], region, country)))),
                "lat": candidate["latitude"],
                "lon": candidate["longitude"],
            }
            cache.set(cache_key, place, 86_400)
            return place
    raise PlaceNotFound(f'Could not find “{query}”. Try a city and state or latitude, longitude.')


def _avoid_corridor(route, fraction):
    lat, lon = at_mile(route, route.miles[-1] * fraction)[0]
    # Two square rings together must stay below the public server's 10 km limit.
    radius = min(.36, route.miles[-1] * .025)
    dy = radius / 69
    dx = dy / max(.1, cos(radians(lat)))
    return [[lon + x * dx, lat + y * dy] for x, y in (
        (-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1),
    )]


def _collect_routes(query, api_params, routes, seen):
    payload = get_json(ROUTING_URL, {"json": json.dumps(query, separators=(",", ":")), **api_params})
    trips = [payload["trip"], *(alternate["trip"] for alternate in payload.get("alternates", ()))]
    for trip in trips:
        leg = trip["legs"][0]
        if leg["shape"] in seen:
            continue
        seen.add(leg["shape"])
        summary = trip["summary"]
        candidate = make_route(
            decode_polyline(leg["shape"]), summary["length"], summary["time"], leg.get("maneuvers", ()),
        )
        if routes and "exclude_polygons" in query:
            if candidate.miles[-1] > min(3000, routes[0].miles[-1] * 1.4):
                continue
            if candidate.seconds[-1] > routes[0].seconds[-1] * 1.6:
                continue
        if any(_same_corridor(candidate, previous) for previous in routes):
            continue
        routes.append(candidate)
        if len(routes) == 3:
            return


def _same_corridor(first, second):
    # Ignore small differences in snapping or shape encoding along the same road.
    tolerance = min(.5, first.miles[-1] * .005)
    return all(
        distance(at_mile(first, mile)[0], at_mile(second, mile)[0]) < tolerance
        for mile in (first.miles[-1] * index / 100 for index in range(1, 100))
    )


def truck_routes(origin, destination):
    query = {
        "locations": [
            {"lat": place["lat"], "lon": place["lon"]} for place in (origin, destination)
        ],
        "costing": "truck",
        "alternates": 2,
        "units": "miles",
        "directions_type": "maneuvers",
    }
    if token := os.getenv("VALHALLA_API_KEY"):
        api_params = {"api_key": token}
    else:
        api_params = {}
    route_key = f'route:{origin["lat"]},{origin["lon"]}:{destination["lat"]},{destination["lon"]}'
    if (existing := cache.get(route_key)) is not None:
        return existing
    routes = []
    seen = set()
    try:
        _collect_routes(query, api_params, routes, seen)
    except HTTPError as error:
        if error.code in (400, 404, 422):
            raise PlaceNotFound("The routing provider could not find a truck route between those locations.") from error
        raise ProviderError("Truck routing is temporarily unavailable. Please try again.") from error
    except (URLError, OSError, KeyError, TypeError, IndexError, ValueError, ZeroDivisionError) as error:
        raise ProviderError("Truck routing is temporarily unavailable. Please try again.") from error
    for fraction in (.5, .32, .68):
        if len(routes) >= 3:
            break
        exclusions = [_avoid_corridor(route, fraction) for route in routes]
        try:
            _collect_routes({**query, "exclude_polygons": exclusions}, api_params, routes, seen)
        except HTTPError as error:
            if error.code not in (400, 404, 422):
                break
        except (OSError, KeyError, TypeError, IndexError, ValueError, ZeroDivisionError):
            break
    cache.set(route_key, routes, 600)
    return routes


def _weather_batch(points, start, end):
    params = {
        "latitude": ",".join(str(point[0]) for point in points),
        "longitude": ",".join(str(point[1]) for point in points),
        "hourly": ",".join(VARIABLES),
        "wind_speed_unit": "mph",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "start_date": start.date().isoformat(),
        "end_date": end.date().isoformat(),
    }
    if api_key := os.getenv("WEATHER_API_KEY"):
        params["apikey"] = api_key
    try:
        payload = get_json(WEATHER_URL, params)
        results = payload if isinstance(payload, list) else [payload]
        if len(results) != len(points):
            return {}
        return {
            point: {
                timestamp: row
                for timestamp, *row in zip(
                    location["hourly"]["time"], *(location["hourly"][name] for name in VARIABLES),
                )
            }
            for point, location in zip(points, results)
        }
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def point_key(point):
    return tuple(round(value, 2) for value in point)


def weather_series(points, start, end):
    points = sorted(set(map(point_key, points)))
    prefix = f"weather:{start.date()}:{end.date()}:"
    cache_keys = {point: f"{prefix}{point[0]}:{point[1]}" for point in points}
    cached = cache.get_many(cache_keys.values())
    series = {point: cached[cache_keys[point]] for point in points if cache_keys[point] in cached}
    missing = [point for point in points if point not in series]
    batches = [missing[index:index + 40] for index in range(0, len(missing), 40)]
    if batches:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for batch in pool.map(lambda points: _weather_batch(points, start, end), batches):
                cache.set_many({cache_keys[point]: weather for point, weather in batch.items()}, 900)
                series.update(batch)
    return series


def forecast_at(series, moment):
    timestamp = moment.timestamp()
    hour = int(timestamp // 3600) * 3600
    old = series.get(hour, (None,) * 4)
    fraction = (timestamp - hour) / 3600
    following = series.get(hour + 3600, (None,) * 4) if fraction else old
    # Wind is instantaneous. Precipitation describes the hour ending at the timestamp.
    wind = old[0] + (following[0] - old[0]) * fraction if old[0] is not None and following[0] is not None else None
    _, rain, showers, snow = following
    return (
        wind,
        (rain + showers) / 25.4 if rain is not None and showers is not None else None,
        snow / 2.54 if snow is not None else None,
    )
