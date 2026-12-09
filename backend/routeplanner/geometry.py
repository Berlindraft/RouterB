import math
from collections import defaultdict

MILES_PER_DEGREE = 69.0934
EARTH_RADIUS_MILES = 3958.76
CELL_DEGREES = 0.25
CORRIDOR_MILES = 5.0


def distance(a, b):
    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1, math.sqrt(h)))


def cells(low, high):
    return range(math.floor(low / CELL_DEGREES), math.floor(high / CELL_DEGREES) + 1)


def closest_point(point, start, end):
    lon_scale = MILES_PER_DEGREE * math.cos(math.radians(point[1]))
    dx = (end[0] - start[0]) * lon_scale
    dy = (end[1] - start[1]) * MILES_PER_DEGREE
    px = (point[0] - start[0]) * lon_scale
    py = (point[1] - start[1]) * MILES_PER_DEGREE
    square = dx * dx + dy * dy
    fraction = max(0.0, min(1.0, (px * dx + py * dy) / square)) if square else 0.0
    offset = math.hypot(px - fraction * dx, py - fraction * dy)
    location = tuple(a + fraction * (b - a) for a, b in zip(start, end))
    return offset, fraction, location


def nearby_stations(route, stations):
    """Return (route mile, offset, projected coordinate, station) for each near-route provider."""
    if not route.miles:
        return []
    grid = defaultdict(list)
    segments = []
    cumulative = 0.0
    for start, end in zip(route.coordinates, route.coordinates[1:]):
        length = distance(start, end)
        if not length:
            continue
        index = len(segments)
        for col in cells(min(start[0], end[0]), max(start[0], end[0])):
            for row in cells(min(start[1], end[1]), max(start[1], end[1])):
                grid[col, row].append(index)
        segments.append((start, end, cumulative, length))
        cumulative += length
    if not cumulative:
        return []

    scale = route.miles / cumulative
    lat_delta = CORRIDOR_MILES / MILES_PER_DEGREE
    candidates = []
    for station in stations:
        lon, lat = station.lon, station.lat
        lon_delta = lat_delta / max(0.01, math.cos(math.radians(abs(lat) + lat_delta)))
        indexes = {idx for col in cells(lon - lon_delta, lon + lon_delta)
                   for row in cells(lat - lat_delta, lat + lat_delta) for idx in grid.get((col, row), ())}
        best = None
        for idx in indexes:
            start, end, begin, length = segments[idx]
            offset, fraction, point = closest_point((lon, lat), start, end)
            mile = (begin + fraction * length) * scale
            if offset <= CORRIDOR_MILES and mile < route.miles - 1e-6:
                choice = offset, mile, point
                if best is None or choice < best:
                    best = choice
        if best is not None:
            offset, mile, point = best
            candidates.append((mile, offset, point, station))
    return candidates
