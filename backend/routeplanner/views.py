import json
import math
from uuid import uuid4

from django.core.cache import cache
from django.core.exceptions import RequestDataTooBig
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .catalog import stations
from .fuel import MAX_RANGE, MPG, TANK_GALLONS, optimize
from .geometry import CORRIDOR_MILES, nearby_stations
from .map_svg import render_map
from .providers import PlanningError, geocode, road_route


def failure(code, message, status):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


@require_GET
def about(request):
    return JsonResponse({
        "service": "RouterB",
        "route_endpoint": {"method": "POST", "path": reverse("route"),
                           "example": {"start": "Dallas, TX", "finish": "Denver, CO"}},
        "health": reverse("health"),
    })


@require_GET
def health(request):
    try:
        count = len(stations())
    except (OSError, ValueError, KeyError):
        return failure("catalog_unavailable", "Fuel and place data could not be loaded.", 503)
    return JsonResponse({"status": "ok", "priced_stations": count})


def read_trip(request):
    if request.content_type != "application/json":
        raise PlanningError("unsupported_media_type", "Send Content-Type: application/json.", 415)
    try:
        data = json.loads(request.body)
    except RequestDataTooBig as exc:
        raise PlanningError("payload_too_large", "The JSON body cannot exceed 4 KiB.", 413) from exc
    except ValueError as exc:
        raise PlanningError("invalid_json", "Send a valid JSON object.", 400) from exc
    if not isinstance(data, dict):
        raise PlanningError("invalid_json", "Send a valid JSON object.", 400)
    start, finish = data.get("start"), data.get("finish")
    for label, value in (("start", start), ("finish", finish)):
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 160:
            raise PlanningError("invalid_location", f"'{label}' must be a non-empty US location, up to 160 characters.", 400)
    fuel = data.get("initial_fuel_gallons", TANK_GALLONS)
    if isinstance(fuel, bool) or not isinstance(fuel, (float, int)) or not 0 <= fuel <= TANK_GALLONS:
        raise PlanningError("invalid_fuel", f"'initial_fuel_gallons' must be a number from 0 to {TANK_GALLONS}.", 400)
    return start.strip(), finish.strip(), float(fuel)


def serialize_purchase(purchase):
    mile, offset, point, station = purchase.candidate
    return {
        "station_id": station.site_id, "name": station.name, "address": station.address,
        "city": station.city, "state": station.state,
        "location_accuracy": station.accuracy,
        "station_reference": [station.lon, station.lat],
        "route_position": list(point),
        "mile_from_start": round(mile, 2), "offset_from_route_miles": round(offset, 2),
        "price_per_gallon_usd": round(station.price, 6),
        "gallons_purchased": round(purchase.gallons, 4), "cost_usd": round(purchase.cost, 2),
    }


@csrf_exempt
@require_POST
def create_route(request):
    try:
        start_name, finish_name, initial = read_trip(request)
        catalog = stations()
        start, finish = geocode(start_name), geocode(finish_name)
        route = road_route(start, finish)
        candidates = nearby_stations(route, catalog) if route.miles > initial * MPG else []
        purchases, ending = optimize(route.miles, candidates, initial)
    except PlanningError as exc:
        return failure(exc.code, str(exc), exc.status)
    except (OSError, ValueError, KeyError):
        return failure("catalog_unavailable", "Fuel and place data could not be loaded.", 503)

    stops = [serialize_purchase(item) for item in purchases]
    features = [{"type": "Feature", "properties": {"kind": "route"},
                 "geometry": {"type": "LineString", "coordinates": route.coordinates}}]
    for index, stop in enumerate(stops, start=1):
        features.append({"type": "Feature", "properties": {"kind": "fuel_stop", "number": index, **stop},
                         "geometry": {"type": "Point", "coordinates": stop["route_position"]}})
    for kind, label, point in (("start", start_name, route.coordinates[0]), ("finish", finish_name, route.coordinates[-1])):
        features.append({"type": "Feature", "properties": {"kind": kind, "label": label},
                         "geometry": {"type": "Point", "coordinates": point}})

    cost = round(math.fsum(item.cost for item in purchases), 2)
    map_id = uuid4()
    cache.set(f"map:{map_id}", (route.coordinates, stops, start_name, finish_name, route.miles, cost), timeout=1800)
    return JsonResponse({
        "start": {"label": start_name, "coordinates": [start.lon, start.lat]},
        "finish": {"label": finish_name, "coordinates": [finish.lon, finish.lat]},
        "distance_miles": round(route.miles, 2),
        "driving_duration_minutes": round(route.seconds / 60, 1),
        "fuel": {
            "mpg": MPG, "max_range_miles": MAX_RANGE, "tank_capacity_gallons": TANK_GALLONS,
            "initial_gallons": initial, "consumed_gallons": round(route.miles / MPG, 4),
            "purchased_gallons": round(math.fsum(item.gallons for item in purchases), 4),
            "ending_gallons": round(ending, 4),
            "total_cost_usd": cost, "stops": stops,
        },
        "assumptions": {
            "total_cost": "Fuel purchased during the trip. Fuel already in the tank is excluded.",
            "location_accuracy": "Each station uses known coordinates, a street-address geocode, or an estimated city centroid.",
            "route_model": f"Stations within {CORRIDOR_MILES:g} miles are projected onto the chosen route. Detour mileage is excluded.",
        },
        "map_url": reverse("route-map", kwargs={"map_id": map_id}),
        "map_attribution": "© OpenStreetMap contributors; routing by OSRM",
        "map": {"type": "FeatureCollection", "features": features},
    })


@require_GET
def route_map(request, map_id):
    payload = cache.get(f"map:{map_id}")
    if payload is None:
        return failure("map_expired", "This map has expired. Plan the route again to get a new map.", 404)
    response = HttpResponse(render_map(*payload), content_type="image/svg+xml; charset=utf-8")
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
