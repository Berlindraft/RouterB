import math
import re
import time
from dataclasses import dataclass
from functools import lru_cache
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json

from django.conf import settings
from django.core.cache import cache

from .catalog import Place, STATES, normalize, places

METERS_PER_MILE = 1609.344
USER_AGENT = "RouterB/1.0 Django route assessment (local demo)"
_lock = Lock()
_last_osrm_call = 0.0


class PlanningError(Exception):
    def __init__(self, code, message, status):
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass(frozen=True, slots=True)
class Route:
    coordinates: tuple
    miles: float
    seconds: float


def get_json(url, service):
    try:
        with urlopen(Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}), timeout=12) as response:
            return json.load(response)
    except HTTPError as exc:
        if service == "Routing" and exc.code == 400:
            try:
                if json.load(exc).get("code") in {"NoSegment", "NoRoute"}:
                    raise PlanningError("no_road_route", "No drivable route was found.", 422) from exc
            except ValueError:
                pass
        raise PlanningError("provider_unavailable", f"{service} provider is temporarily unavailable.", 502) from exc
    except (URLError, TimeoutError, ValueError, OSError) as exc:
        raise PlanningError("provider_unavailable", f"{service} provider is temporarily unavailable.", 502) from exc


@lru_cache(maxsize=512)
def geocode(label):
    by_state, by_name = places()
    city_and_state = re.fullmatch(r"(.+?)[, ]+([a-zA-Z]{2})", label)
    if city_and_state and (state := city_and_state[2].upper()) in STATES:
        result = by_state.get((normalize(city_and_state[1]), state))
        if result:
            return result
    elif not re.search(r"\d", label):
        matches = by_name.get(normalize(label), ())
        if matches:
            return max(matches, key=lambda place: place.population)

    if re.search(r"\d", label):
        query = urlencode({"address": label, "benchmark": "Public_AR_Current", "format": "json"})
        result = get_json(f"https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?{query}", "Address")
        for match in result.get("result", {}).get("addressMatches", []):
            address = match.get("addressComponents", {})
            state = address.get("state")
            if state in STATES:
                coords = match["coordinates"]
                return Place(match["matchedAddress"], state, coords["x"], coords["y"], 0)
    raise PlanningError("location_not_found", f"Could not match '{label}'. Use a US city and its two-letter state code, or a full US street address.", 422)


def road_route(start, finish):
    global _last_osrm_call
    endpoints = f"{start.lon:.6f},{start.lat:.6f};{finish.lon:.6f},{finish.lat:.6f}"
    if (start.lon, start.lat) == (finish.lon, finish.lat):
        point = (start.lon, start.lat)
        return Route((point, point), 0.0, 0.0)
    key = f"osrm:{settings.OSRM_URL}:{endpoints}"
    if (route := cache.get(key)) is not None:
        return route
    # The shared FOSSGIS demo allows at most one request per second. Recheck after waiting.
    with _lock:
        if (route := cache.get(key)) is not None:
            return route
        time.sleep(max(0, 1.05 - (time.monotonic() - _last_osrm_call)))
        _last_osrm_call = time.monotonic()
        query = "overview=full&geometries=geojson&steps=false&alternatives=false"
        result = get_json(f"{settings.OSRM_URL}/route/v1/driving/{endpoints}?{query}", "Routing")
        if result.get("code") in {"NoRoute", "NoSegment"}:
            raise PlanningError("no_road_route", "No drivable route was found.", 422)
        try:
            primary = result["routes"][0]
            coordinates = tuple(tuple(pair) for pair in primary["geometry"]["coordinates"])
            distance = float(primary["distance"])
            seconds = float(primary["duration"])
            if (len(coordinates) < 2 or not math.isfinite(distance) or not math.isfinite(seconds)
                    or distance < 0 or seconds < 0
                    or any(len(pair) != 2 or not all(math.isfinite(x) for x in pair) for pair in coordinates)):
                raise ValueError("Invalid route geometry or summary")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise PlanningError("invalid_route", "The routing provider returned an invalid route.", 502) from exc
        route = Route(coordinates, distance / METERS_PER_MILE, seconds)
        cache.set(key, route, timeout=3600)
        return route
