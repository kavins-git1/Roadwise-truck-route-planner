from bisect import bisect_left
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt


@dataclass
class Route:
    coordinates: list
    miles: list
    seconds: list


def distance(a, b):
    lat1, lat2 = radians(a[0]), radians(b[0])
    lat_diff = lat2 - lat1
    lon_diff = radians(b[1] - a[1])
    chord = sin(lat_diff / 2) ** 2 + cos(lat1) * cos(lat2) * sin(lon_diff / 2) ** 2
    return 3958.76 * 2 * asin(sqrt(min(chord, 1)))


def interpolate(a, b, fraction):
    delta_lon = (b[1] - a[1] + 180) % 360 - 180
    return [a[0] + (b[0] - a[0]) * fraction, (a[1] + delta_lon * fraction + 180) % 360 - 180]


def decode_polyline(encoded):
    coordinates = []
    values = [0, 0]
    index = 0
    while index < len(encoded):
        for axis in range(2):
            result = shift = 0
            while True:
                chunk = ord(encoded[index]) - 63
                index += 1
                result |= (chunk & 31) << shift
                if chunk < 32:
                    break
                shift += 5
            values[axis] += ~(result >> 1) if result & 1 else result >> 1
        coordinates.append([value / 1_000_000 for value in values])
    return coordinates


def make_route(points, total_miles, total_seconds, maneuvers=()):
    if len(points) < 2 or total_miles <= 0 or total_seconds <= 0:
        raise ValueError("Route has no usable geometry.")
    edge_miles = [distance(a, b) for a, b in zip(points, points[1:])]
    edge_seconds = [0.0] * len(edge_miles)
    covered = [False] * len(edge_miles)
    for maneuver in maneuvers:
        start, end = maneuver["begin_shape_index"], maneuver["end_shape_index"]
        length = sum(edge_miles[start:end])
        if length <= 0:
            continue
        for index in range(start, end):
            edge_seconds[index] = maneuver["time"] * edge_miles[index] / length
            covered[index] = True
    for index, matched in enumerate(covered):
        if not matched:
            edge_seconds[index] = total_seconds * edge_miles[index] / total_miles
    if not sum(edge_seconds):
        edge_seconds = edge_miles

    def cumulative(weights, total):
        scale = total / sum(weights)
        result = [0.0]
        for weight in weights:
            result.append(result[-1] + weight * scale)
        result[-1] = total
        return result

    return Route(points, cumulative(edge_miles, total_miles), cumulative(edge_seconds, total_seconds))


def at_mile(route, mile):
    if mile <= 0:
        return route.coordinates[0], 0, 0
    if mile >= route.miles[-1]:
        return route.coordinates[-1], route.seconds[-1], len(route.miles) - 1
    upper = bisect_left(route.miles, mile)
    lower = upper - 1
    fraction = (mile - route.miles[lower]) / (route.miles[upper] - route.miles[lower])
    coordinate = interpolate(route.coordinates[lower], route.coordinates[upper], fraction)
    elapsed = route.seconds[lower] + (route.seconds[upper] - route.seconds[lower]) * fraction
    return coordinate, elapsed, upper


def segment(route, start, end):
    first, _, first_upper = at_mile(route, start)
    last, _, last_upper = at_mile(route, end)
    return [first, *route.coordinates[first_upper:last_upper], last]


def checkpoint_miles(total, spacing):
    return [*(mile for mile in range(0, int(total) + 1, spacing) if mile < total), total]
