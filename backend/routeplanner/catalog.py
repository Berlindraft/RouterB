import csv
import gzip
import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from statistics import median

from django.conf import settings

STATES = set("""
    AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS
    MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY
""".split())


def normalize(name):
    normalized = unicodedata.normalize("NFKD", name.casefold().strip())
    return re.sub(r"[^a-z0-9]", "", normalized.encode("ascii", "ignore").decode())


@dataclass(frozen=True, slots=True)
class Place:
    name: str
    state: str
    lon: float
    lat: float
    population: int


@dataclass(frozen=True, slots=True)
class Station:
    site_id: str
    name: str
    address: str
    city: str
    state: str
    price: float
    lon: float
    lat: float
    accuracy: str


@lru_cache(maxsize=1)
def places():
    by_state = {}
    with gzip.open(settings.PLACE_CSV, "rt", encoding="utf-8", newline="") as data:
        for name, state, lon, lat, population in csv.reader(data):
            place = Place(name, state, float(lon), float(lat), int(population))
            key = normalize(name), state
            if key not in by_state or by_state[key].population < place.population:
                by_state[key] = place
    for alias, original, state in [("NYC", "New York City", "NY"), ("New York", "New York City", "NY"),
                                   ("Saint Louis", "St. Louis", "MO"), ("Washington DC", "Washington", "DC")]:
        place = by_state.get((normalize(original), state))
        if place:
            by_state[normalize(alias), state] = place
    by_name = defaultdict(list)
    for (name, _), place in by_state.items():
        by_name[name].append(place)
    return by_state, by_name


def station_overrides():
    if not settings.STATION_COORDINATES_CSV.exists():
        return {}
    with settings.STATION_COORDINATES_CSV.open(encoding="utf-8-sig", newline="") as data:
        fixes = {}
        for row in csv.DictReader(data):
            lon, lat = float(row["lon"]), float(row["lat"])
            if not (math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError("Invalid coordinates in station override file.")
            accuracy = (row.get("accuracy") or "station").strip()
            if accuracy not in {"station", "address_geocode"}:
                raise ValueError("Unknown accuracy in station coordinate override.")
            address = (row.get("address") or "").strip()
            fixes[row["OPIS Truckstop ID"].strip()] = lon, lat, accuracy, address
        return fixes


@lru_cache(maxsize=1)
def stations():
    details, prices = {}, defaultdict(list)
    with settings.FUEL_CSV.open(encoding="utf-8-sig", newline="") as data:
        reader = csv.DictReader(data)
        required = {"OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Retail Price"}
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError("Invalid fuel-price CSV header.")
        for row in reader:
            if any(row.get(key) is None for key in required):
                continue
            site = row["OPIS Truckstop ID"].strip()
            if not site:
                continue
            try:
                price = Decimal(row["Retail Price"].strip())
            except InvalidOperation:
                continue
            if not price.is_finite() or price <= 0:
                continue
            details.setdefault(site, tuple(row[key].strip() for key in ("Truckstop Name", "Address", "City", "State")))
            prices[site].append(price)

    coordinates = station_overrides()
    by_state, _ = places()
    result = []
    for site, (name, address, city, state) in details.items():
        state = state.upper()
        place = by_state.get((normalize(city), state))
        if state not in STATES or (site not in coordinates and not place):
            continue
        lon, lat, accuracy, corrected_address = (
            coordinates[site] if site in coordinates else (place.lon, place.lat, "city_centroid", "")
        )
        result.append(Station(site, name, corrected_address or address, city, state,
                              float(median(prices[site])), lon, lat, accuracy))
    if not result:
        raise ValueError("The fuel-price CSV yielded no geocoded stations.")
    return tuple(result)
